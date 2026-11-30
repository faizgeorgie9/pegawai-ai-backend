"""R4 User-Owned AI Accounts: BYOK API keys & OpenRouter OAuth PKCE, encrypted per user and synced to owned Hermes profiles."""
import base64
import hashlib
import logging
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote, urlencode

import httpx

from . import config, connections, db, hermes, settings
from .errors import ApiError

log = logging.getLogger("bff.ai_accounts")

HTTP_TIMEOUT = 15.0
OPENROUTER_AUTH_URL = "https://openrouter.ai/auth"
OPENROUTER_EXCHANGE_URL = "https://openrouter.ai/api/v1/auth/keys"
OPENROUTER_VERIFY_URL = "https://openrouter.ai/api/v1/auth/key"
STATE_TTL = timedelta(minutes=10)

PROVIDERS: dict[str, dict[str, Any]] = {
    "openrouter": {
        "name": "OpenRouter",
        "method": "oauth",
        "env_var": "OPENROUTER_API_KEY",
        "hermes_slugs": ("openrouter",),
        "test_url": OPENROUTER_VERIFY_URL,
        "auth_type": "bearer",
    },
    "anthropic": {
        "name": "Anthropic",
        "method": "api_key",
        "env_var": "ANTHROPIC_API_KEY",
        "hermes_slugs": ("anthropic",),
        "test_url": "https://api.anthropic.com/v1/models",
        "auth_type": "anthropic",
    },
    "openai": {
        "name": "OpenAI",
        "method": "api_key",
        "env_var": "OPENAI_API_KEY",
        "hermes_slugs": ("openai",),
        "test_url": "https://api.openai.com/v1/models",
        "auth_type": "bearer",
    },
    "gemini": {
        "name": "Google Gemini",
        "method": "api_key",
        "env_var": "GEMINI_API_KEY",
        "hermes_slugs": ("gemini", "google"),
        "test_url": "https://generativelanguage.googleapis.com/v1beta/models",
        "auth_type": "gemini",
    },
    "opencode-zen": {
        "name": "OpenCode Zen",
        "method": "api_key",
        "env_var": "OPENCODE_ZEN_API_KEY",
        "hermes_slugs": ("opencode-zen", "opencode"),
        "test_url": "https://opencode.ai/zen/v1/models",
        "auth_type": "bearer",
    },
    "opencode-go": {
        "name": "OpenCode Go",
        "method": "api_key",
        "env_var": "OPENCODE_GO_API_KEY",
        "hermes_slugs": ("opencode-go",),
        "test_url": "https://opencode.ai/zen/go/v1/models",
        "auth_type": "bearer",
    },
}

UNAVAILABLE_PROVIDERS: dict[str, dict[str, str]] = {
    "claude-subscription": {
        "name": "Claude Pro / Max Subscription",
        "reason": "Belum tersedia — ketentuan Anthropic melarang penggunaan langganan Claude Pro/Max pada aplikasi pihak ketiga.",
    },
    "chatgpt-subscription": {
        "name": "ChatGPT / Codex Subscription",
        "reason": "Belum tersedia — ketentuan OpenAI mewajibkan token login ChatGPT/Codex disimpan di perangkat pengguna, bukan server.",
    },
    "copilot": {
        "name": "GitHub Copilot",
        "reason": "Belum tersedia — GitHub Copilot tidak menyediakan API publik resmi untuk integrasi pihak ketiga.",
    },
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash(state: str) -> str:
    return hashlib.sha256(state.encode("utf-8")).hexdigest()


def _challenge(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("utf-8")).digest()).rstrip(b"=").decode("ascii")


def _app_redirect(query: Optional[dict[str, str]] = None) -> str:
    base = f"{config.PUBLIC_BASE_URL}/#/pengaturan/akun-ai"
    return f"{base}?{urlencode(query)}" if query else base


def _require_provider(provider: str) -> dict[str, Any]:
    p = (provider or "").strip().lower()
    if p in UNAVAILABLE_PROVIDERS:
        raise ApiError(400, UNAVAILABLE_PROVIDERS[p]["reason"])
    if p not in PROVIDERS:
        raise ApiError(404, "Penyedia AI tidak dikenal")
    return {"id": p, **PROVIDERS[p]}


def _clean_secret(raw: Any) -> str:
    if not isinstance(raw, str):
        raise ApiError(400, "Kunci API wajib diisi")
    s = raw.strip()
    if len(s) < 8 or len(s) > 512 or any(c.isspace() or ord(c) < 32 for c in s):
        raise ApiError(400, "Format kunci API tidak valid")
    return s


def _last4(secret: str) -> str:
    return secret[-4:] if len(secret) >= 4 else secret


# ---------- profile .env synchronization ----------

def _set_env_var(env_path: Path, var_name: str, value: str) -> bool:
    """Safely insert or update `var_name=value` inside a profile `.env` file without touching other keys."""
    if not env_path.parent.is_dir():
        return False
    text = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
    line = f"{var_name}={value}"
    pat = re.compile(rf"^{re.escape(var_name)}=.*$", re.M)
    if re.search(rf"^{re.escape(var_name)}={re.escape(value)}\s*$", text, re.M):
        return False
    if pat.search(text):
        new_text = pat.sub(lambda _: line, text, count=1)
    else:
        sep = "" if (not text or text.endswith("\n")) else "\n"
        new_text = f"{text}{sep}{line}\n"
    env_path.write_text(new_text, encoding="utf-8")
    return True


def _remove_env_var(env_path: Path, var_name: str) -> bool:
    """Remove `var_name=...` lines from a profile `.env` file while preserving all other variables."""
    if not env_path.is_file():
        return False
    lines = env_path.read_text(encoding="utf-8").splitlines(keepends=True)
    prefix = f"{var_name}="
    kept = [ln for ln in lines if not ln.startswith(prefix)]
    if len(kept) == len(lines):
        return False
    env_path.write_text("".join(kept), encoding="utf-8")
    return True


async def _user_bot_ids(user_id: str) -> list[str]:
    rows = await db.q("select id from bots where user_id = %s and deleted_at is null", user_id)
    return [r["id"] for r in rows]


async def _sync_env_to_user_profiles(user_id: str, env_var: str, value: Optional[str]) -> None:
    """Write or remove an env key across every Hermes profile owned by `user_id`."""
    for bot_id in await _user_bot_ids(user_id):
        try:
            env_path = hermes.profile_dir(bot_id) / ".env"
            if value is None:
                _remove_env_var(env_path, env_var)
            else:
                _set_env_var(env_path, env_var, value)
        except Exception:
            log.warning("Failed to sync %s for profile %s", env_var, bot_id)


async def sync_profile_credentials(user_id: str, bot_id: str) -> None:
    """Populate newly created bot's `.env` with all active AI credentials owned by `user_id`."""
    rows = await db.q(
        "select provider, secret_enc, status from ai_credentials where user_id = %s and status = 'ok'",
        user_id,
    )
    if not rows:
        return
    try:
        env_path = hermes.profile_dir(bot_id) / ".env"
    except ApiError:
        return
    for r in rows:
        spec = PROVIDERS.get(r["provider"])
        if not spec:
            continue
        try:
            secret = connections.decrypt(r["secret_enc"])
            _set_env_var(env_path, spec["env_var"], secret)
        except ApiError:
            continue


# ---------- upstream connection verification ----------

def _verify_headers(spec: dict[str, Any], key: str) -> dict[str, str]:
    atype = spec["auth_type"]
    if atype == "anthropic":
        return {"x-api-key": key, "anthropic-version": "2023-06-01"}
    if atype == "gemini":
        return {"x-goog-api-key": key}
    return {"Authorization": f"Bearer {key}"}


async def verify_provider_key(spec: dict[str, Any], key: str) -> bool:
    """Verify key against provider API. Returns True if accepted, False if rejected (401/403/400), raises 502 on outage."""
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
            r = await client.get(spec["test_url"], headers=_verify_headers(spec, key))
    except httpx.HTTPError:
        raise ApiError(502, f"Gagal menghubungi {spec['name']}. Coba lagi sebentar.")

    if r.status_code in (200, 429):
        return True
    if r.status_code in (400, 401, 403, 404, 422):
        return False
    raise ApiError(502, f"Gagal memverifikasi kunci di {spec['name']} (kode {r.status_code}).")


# ---------- CRUD & actions ----------

async def list_accounts(user_id: str) -> dict[str, Any]:
    rows = {
        r["provider"]: r
        for r in await db.q(
            "select id, provider, method, label, last4, status, checked_at, created_at "
            "from ai_credentials where user_id = %s",
            user_id,
        )
    }
    providers_out: list[dict[str, Any]] = []
    for pid, spec in PROVIDERS.items():
        r = rows.get(pid)
        item: dict[str, Any] = {
            "id": pid,
            "name": spec["name"],
            "available": True,
            "connected": r is not None,
            "method": r["method"] if r else spec["method"],
        }
        if r is not None:
            item["last4"] = r["last4"]
            item["status"] = r["status"]
            item["checked_at"] = r["checked_at"]
        providers_out.append(item)

    for pid, info in UNAVAILABLE_PROVIDERS.items():
        providers_out.append({
            "id": pid,
            "name": info["name"],
            "available": False,
            "connected": False,
            "reason": info["reason"],
        })
    return {"providers": providers_out}


async def _upsert_credential(
    *,
    user_id: str,
    provider: str,
    secret: str,
    method: str,
    label: str = "",
) -> dict[str, Any]:
    spec = PROVIDERS[provider]
    enc = connections.encrypt(secret)  # enforces CONNECTIONS_KEY presence before write
    last4 = _last4(secret)
    cid = f"aic_{uuid.uuid4().hex[:20]}"
    await db.ex(
        """
        INSERT INTO ai_credentials (id, user_id, provider, method, label, secret_enc, last4, status, checked_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, 'ok', now())
        ON CONFLICT (user_id, provider) DO UPDATE SET
            method = excluded.method,
            label = excluded.label,
            secret_enc = excluded.secret_enc,
            last4 = excluded.last4,
            status = 'ok',
            checked_at = now(),
            updated_at = now()
        """,
        cid, user_id, provider, method, label, enc, last4,
    )
    await _sync_env_to_user_profiles(user_id, spec["env_var"], secret)
    settings.invalidate_model_cache(user_id)
    return {"status": "ok", "last4": last4, "provider": provider}


async def save_api_key(user_id: str, provider: str, body: dict[str, Any]) -> dict[str, Any]:
    spec = _require_provider(provider)
    key = _clean_secret((body or {}).get("api_key"))
    connections._fernet()  # ensure storage encryption key is configured before external call
    ok = await verify_provider_key(spec, key)
    if not ok:
        raise ApiError(422, f"Kunci tidak diterima oleh {spec['name']}.")
    label = str((body or {}).get("label") or "").strip()[:60]
    return await _upsert_credential(user_id=user_id, provider=spec["id"], secret=key, method="api_key", label=label)


async def test_account(user_id: str, provider: str) -> dict[str, Any]:
    spec = _require_provider(provider)
    row = await db.q1(
        "select id, secret_enc, last4 from ai_credentials where user_id = %s and provider = %s",
        user_id, spec["id"],
    )
    if not row:
        raise ApiError(404, f"Akun {spec['name']} belum tersambung.")
    secret = connections.decrypt(row["secret_enc"])
    ok = await verify_provider_key(spec, secret)
    new_status = "ok" if ok else "invalid"
    await db.ex(
        "update ai_credentials set status = %s, checked_at = now(), updated_at = now() where user_id = %s and provider = %s",
        new_status, user_id, spec["id"],
    )
    settings.invalidate_model_cache(user_id)
    return {"status": new_status, "last4": row["last4"]}


async def disconnect_account(user_id: str, provider: str) -> None:
    spec = _require_provider(provider)
    await db.ex("delete from ai_credentials where user_id = %s and provider = %s", user_id, spec["id"])
    await _sync_env_to_user_profiles(user_id, spec["env_var"], None)
    await db.ex(
        "update bots set model = null, provider = null where user_id = %s and deleted_at is null and lower(coalesce(provider, '')) = any(%s)",
        user_id, list(spec["hermes_slugs"]),
    )
    settings.invalidate_model_cache(user_id)


# ---------- OpenRouter OAuth PKCE ----------

async def start_openrouter_oauth(user_id: str) -> dict[str, str]:
    connections._fernet()
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    await db.ex("delete from oauth_states where expires_at < now()")
    await db.ex(
        "insert into oauth_states (state_hash, user_id, provider, verifier, expires_at) values (%s, %s, %s, %s, %s)",
        _hash(state), user_id, "openrouter", verifier, _now() + STATE_TTL,
    )
    callback_url = f"{config.PUBLIC_BASE_URL}/bff/api/ai-accounts/openrouter/callback?state={quote(state, safe='')}"
    url = f"{OPENROUTER_AUTH_URL}?{urlencode({'callback_url': callback_url, 'code_challenge': _challenge(verifier), 'code_challenge_method': 'S256'})}"
    return {"url": url}


async def openrouter_callback(params: dict[str, Any]) -> str:
    state = (params or {}).get("state")
    if not state or not isinstance(state, str):
        return _app_redirect({"connect": "error", "reason": "state"})
    row = await db.q1("delete from oauth_states where state_hash = %s returning *", _hash(state))
    if not row or row.get("provider") != "openrouter":
        return _app_redirect({"connect": "error", "reason": "state"})
    exp = row.get("expires_at")
    if exp is not None:
        exp_utc = exp if exp.tzinfo is not None else exp.replace(tzinfo=timezone.utc)
        if exp_utc < _now():
            return _app_redirect({"connect": "error", "reason": "state"})

    if params.get("error") or not params.get("code"):
        return _app_redirect({"connect": "error", "reason": "denied"})

    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
            r = await client.post(
                OPENROUTER_EXCHANGE_URL,
                json={
                    "code": str(params["code"]),
                    "code_verifier": row["verifier"],
                    "code_challenge_method": "S256",
                },
            )
        if r.status_code != 200:
            return _app_redirect({"connect": "error", "reason": "exchange"})
        key = _clean_secret((r.json() or {}).get("key"))
    except (httpx.HTTPError, ValueError, ApiError):
        return _app_redirect({"connect": "error", "reason": "exchange"})

    try:
        await _upsert_credential(
            user_id=row["user_id"],
            provider="openrouter",
            secret=key,
            method="oauth",
            label="OpenRouter OAuth",
        )
    except ApiError:
        return _app_redirect({"connect": "error", "reason": "storage"})

    return _app_redirect({"connect": "ok", "provider": "openrouter"})
