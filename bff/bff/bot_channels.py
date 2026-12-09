"""R3 Per-Agent Telegram Bots: Managed Bots (Bot API 9.6) + @BotFather manual token fallback.

Tokens are encrypted at rest (Fernet CONNECTIONS_KEY), written to `<HERMES_HOME>/profiles/<slug>/.env`
as `TELEGRAM_BOT_TOKEN` and `TELEGRAM_ALLOWED_USERS`, hardened for Telegram toolsets, and hot-reloaded
via Hermes gateway `rescan-profiles` (with 30s automatic fallback). Tokens are never logged or returned.
"""
import asyncio
import json
import logging
import re
import secrets
import sys
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from urllib.parse import urlencode

import httpx

from . import ai_accounts, bots, config, connections, db, harden, hermes, workspace
from .errors import ApiError

log = logging.getLogger("bff.bot_channels")

TELEGRAM_API_BASE = "https://api.telegram.org"
PAIRING_TTL = timedelta(minutes=15)
MAX_ALLOWED_USERS = 20
_TOKEN_RE = re.compile(r"^\d{6,14}:[A-Za-z0-9_-]{20,}$")
_DEAD_TOKEN_MSG = "Bot tidak bisa dipakai lagi. Hubungkan ulang."


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _manager_token() -> str:
    return (
        getattr(config, "TELEGRAM_MANAGER_BOT_TOKEN", "").strip()
        or ""
    )


def _manager_username() -> str:
    return (getattr(config, "TELEGRAM_MANAGER_BOT_USERNAME", "pegawai_ai_bot") or "pegawai_ai_bot").strip().lstrip("@")


def _manager_webhook_secret() -> str:
    return (getattr(config, "TELEGRAM_MANAGER_WEBHOOK_SECRET", "") or "").strip()


def require_manager_webhook_secret(secret_token: Optional[str]) -> None:
    expected = _manager_webhook_secret()
    if not expected or secret_token != expected:
        log.warning("Telegram manager webhook unauthorized")
        raise ApiError(401, "Unauthorized: Invalid Telegram webhook secret token")


async def _require_admin(user_id: str, slug: str, role: Optional[str] = None) -> dict:
    bot = await bots.get_bot(user_id, slug)
    resolved = role.strip() if isinstance(role, str) and role.strip() else None
    if not resolved:
        urow = await db.q1("select role from users where id = %s", user_id)
        resolved = str((urow or {}).get("role") or "member")
    if not workspace.is_admin(resolved):
        raise ApiError(403, "Hanya pemilik atau admin yang boleh mengatur sambungan Telegram pegawai.")
    return bot


def suggest_bot_username(bot: dict) -> str:
    """Build a valid Telegram bot username (5..32 chars, ending with `_bot`)."""
    base = re.sub(r"[^a-z0-9]+", "", (bot.get("id") or bot.get("name") or "agen").lower())
    if not base or not base[0].isalpha():
        base = "a" + base
    suffix = secrets.token_hex(2)
    head = base[:22].rstrip("_") or "agen"
    username = f"{head}_{suffix}_bot"
    if len(username) < 5:
        username = f"ai_{username}"
    return username[:32]


def _sync_profile_telegram_env(slug: str, token: Optional[str], allowed_user_ids: list[int]) -> None:
    """Write or clear `TELEGRAM_BOT_TOKEN` & `TELEGRAM_ALLOWED_USERS` inside `<profile>/.env` and harden toolsets."""
    try:
        profile_dir = hermes.profile_dir(slug)
    except ApiError:
        return
    if not profile_dir.is_dir():
        return
    env_path = profile_dir / ".env"
    if token:
        ai_accounts._set_env_var(env_path, "TELEGRAM_BOT_TOKEN", token)
        # Keep Hermes per-agent polling strictly for 1-on-1 DMs. Group chats are coordinated
        # centrally by BFF `group_sync` + `groups.py` so per-agent bots never spam `/link`,
        # `No home channel`, or duplicate/rogue replies in Telegram groups.
        ai_accounts._set_env_var(env_path, "TELEGRAM_ALLOWED_CHATS", "0")
        ai_accounts._set_env_var(env_path, "TELEGRAM_GUEST_MODE", "false")
        if allowed_user_ids:
            ai_accounts._set_env_var(env_path, "TELEGRAM_ALLOWED_USERS", ",".join(str(x) for x in allowed_user_ids))
        else:
            ai_accounts._remove_env_var(env_path, "TELEGRAM_ALLOWED_USERS")
        harden.harden_telegram(slug)
    else:
        ai_accounts._remove_env_var(env_path, "TELEGRAM_BOT_TOKEN")
        ai_accounts._remove_env_var(env_path, "TELEGRAM_ALLOWED_USERS")
        ai_accounts._remove_env_var(env_path, "TELEGRAM_ALLOWED_CHATS")
        ai_accounts._remove_env_var(env_path, "TELEGRAM_GUEST_MODE")


def _control_socket_mod():
    hermes_repo = config.HERMES_HOME / "hermes-agent"
    if not hermes_repo.is_dir():
        return None
    if str(hermes_repo) not in sys.path:
        sys.path.insert(0, str(hermes_repo))
    try:
        from gateway import control_socket
        return control_socket
    except Exception:
        return None


def _trigger_hermes_rescan_sync() -> Optional[dict]:
    """Ask the running Hermes multiplex gateway to reconcile profile `.env` adapters immediately."""
    cs = _control_socket_mod()
    if cs is None:
        return None
    try:
        fn = getattr(cs, "rescan_gateway_profiles", None) or getattr(cs, "request_rescan_profiles", None)
        return fn(config.HERMES_HOME, timeout=5.0) if callable(fn) else None
    except Exception:
        return None


def _recycle_hermes_profile_sync(slug: str) -> Optional[dict]:
    """Stop & re-serve a single profile so removed/replaced Telegram bot tokens take effect without restarting all bots."""
    cs = _control_socket_mod()
    if cs is None:
        return _trigger_hermes_rescan_sync()
    unserve = getattr(cs, "request_unserve_profile", None)
    serve = getattr(cs, "request_serve_profile_hot", None)
    if callable(unserve) and callable(serve):
        try:
            unserve(config.HERMES_HOME, slug)
            return serve(config.HERMES_HOME, slug)
        except Exception:
            pass
    return _trigger_hermes_rescan_sync()


async def trigger_hermes_rescan(slug: Optional[str] = None, *, recycle: bool = False) -> Optional[dict]:
    if recycle and slug:
        return await asyncio.to_thread(_recycle_hermes_profile_sync, slug)
    return await asyncio.to_thread(_trigger_hermes_rescan_sync)


async def _tg_api(token: str, method: str, payload: Optional[dict] = None, *, timeout: float = 10.0) -> tuple[int, dict]:
    """Call Telegram Bot API without letting httpx or error logs leak the bot token URL."""
    url = f"{TELEGRAM_API_BASE}/bot{token}/{method}"
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            if payload is None:
                resp = await client.get(url)
            else:
                resp = await client.post(url, json=payload)
        data = resp.json() if resp.content else {}
        if not isinstance(data, dict):
            data = {}
        return resp.status_code, data
    except httpx.HTTPError as e:
        log.warning("Telegram API %s request failed: %s", method, type(e).__name__)
        raise ApiError(502, "Gagal menghubungi Telegram. Coba lagi sebentar.")
    except ValueError:
        return 502, {}


def _format_allowed(row: dict) -> list[dict[str, Any]]:
    ids = [int(x) for x in (row.get("allowed_user_ids") or [])]
    names = row.get("allowed_names") or {}
    if isinstance(names, str):
        try:
            names = json.loads(names)
        except ValueError:
            names = {}
    owner_tg = row.get("owner_tg_id")
    out: list[dict[str, Any]] = []
    for i, uid in enumerate(ids):
        sid = str(uid)
        is_owner = (uid == int(owner_tg)) if owner_tg is not None else (i == 0)
        display = str(names.get(sid) or (f"Pemilik ({sid})" if is_owner else f"Pengguna {sid}"))
        entry: dict[str, Any] = {"id": sid, "name": display}
        if is_owner:
            entry["owner"] = True
        out.append(entry)
    return out


def _pairing_view(p: dict) -> dict[str, Any]:
    mgr = str(p.get("manager_username") or _manager_username()).lstrip("@")
    sug = str(p["suggested_username"])
    bot_name = str(p.get("bot_name") or sug)
    link = f"https://t.me/newbot/{mgr}/{sug}?{urlencode({'name': bot_name})}"
    exp = p["expires_at"]
    exp_ts = int(exp.timestamp()) if hasattr(exp, "timestamp") else int(exp)
    return {
        "pairing_id": str(p["id"]),
        "link": link,
        "qr_text": link,
        "expires_at": exp_ts,
    }


def _channel_view(row: Optional[dict], pairing: Optional[dict] = None) -> dict[str, Any]:
    if not row and not pairing:
        return {"status": "none", "allowed": [], "pending": []}
    status = str((row or {}).get("status") or ("pending" if pairing else "none"))
    res: dict[str, Any] = {
        "status": status,
        "allowed": _format_allowed(row) if row else [],
        "pending": list((row or {}).get("pending_users") or []),
    }
    if row and row.get("username"):
        res["username"] = str(row["username"]).lstrip("@")
    if row and row.get("error"):
        res["error"] = str(row["error"])
    if status == "pending" and pairing:
        res["pairing"] = _pairing_view(pairing)
    return res


# ---------- Public Service API ----------

async def start_pairing(user_id: str, slug: str, role: Optional[str] = None) -> dict[str, Any]:
    bot = await _require_admin(user_id, slug, role)
    connections._fernet()  # fail loudly before creating link if CONNECTIONS_KEY is missing

    pid = f"tgp_{secrets.token_hex(8)}"
    suggested = suggest_bot_username(bot)
    mgr = _manager_username()
    exp = _now() + PAIRING_TTL

    await db.ex(
        "update telegram_pairings set status = 'cancelled' where bot_id = %s and user_id = %s and status = 'pending'",
        slug, user_id,
    )
    await db.ex(
        "insert into telegram_pairings (id, user_id, bot_id, suggested_username, manager_username, status, expires_at) "
        "values (%s, %s, %s, %s, %s, 'pending', %s)",
        pid, user_id, slug, suggested, mgr, exp,
    )
    cid = f"bc_{uuid.uuid4().hex[:20]}"
    await db.ex(
        """
        INSERT INTO bot_channels (id, user_id, bot_id, platform, method, status, error)
        VALUES (%s, %s, %s, 'telegram', 'managed', 'pending', NULL)
        ON CONFLICT (bot_id, platform) DO UPDATE SET
            user_id = excluded.user_id,
            status = CASE WHEN bot_channels.status = 'connected' THEN 'connected' ELSE 'pending' END,
            error = CASE WHEN bot_channels.status = 'connected' THEN bot_channels.error ELSE NULL END,
            updated_at = now()
        """,
        cid, user_id, slug,
    )
    return _pairing_view({"id": pid, "manager_username": mgr, "suggested_username": suggested, "bot_name": bot["name"], "expires_at": exp})


async def get_status(user_id: str, slug: str, *, check_health: bool = True) -> dict[str, Any]:
    bot = await bots.get_bot(user_id, slug)
    row = await db.q1(
        "select * from bot_channels where user_id = %s and bot_id = %s and platform = 'telegram'",
        user_id, slug,
    )
    pairing = await db.q1(
        "select * from telegram_pairings where user_id = %s and bot_id = %s and status = 'pending' and expires_at > now() "
        "order by created_at desc limit 1",
        user_id, slug,
    )
    if pairing:
        pairing["bot_name"] = bot["name"]

    if row and row.get("status") == "connected" and row.get("token_enc") and check_health:
        try:
            tok = connections.decrypt(row["token_enc"])
            sc, data = await _tg_api(tok, "getMe", timeout=5.0)
            if sc in (401, 404) or (sc < 500 and not data.get("ok")):
                await db.ex(
                    "update bot_channels set status = 'error', error = %s, updated_at = now() where bot_id = %s and platform = 'telegram'",
                    _DEAD_TOKEN_MSG, slug,
                )
                row["status"] = "error"
                row["error"] = _DEAD_TOKEN_MSG
                _sync_profile_telegram_env(slug, None, [])
                await trigger_hermes_rescan(slug, recycle=True)
        except ApiError:
            pass  # transient Telegram/network failure leaves status as-is

    return _channel_view(row, pairing)


async def _activate_bot_token(
    *,
    user_id: str,
    slug: str,
    token: str,
    tg_bot_id: int,
    username: str,
    method: str,
    owner_tg_id: Optional[int],
    owner_name: Optional[str],
) -> dict[str, Any]:
    conflict = await db.q1(
        "select bot_id from bot_channels where telegram_bot_id = %s and bot_id <> %s and status = 'connected'",
        tg_bot_id, slug,
    )
    if conflict:
        raise ApiError(409, "Bot Telegram ini sudah terhubung ke pegawai lain.")

    existing = await db.q1(
        "select allowed_user_ids, allowed_names, owner_tg_id from bot_channels where user_id = %s and bot_id = %s and platform = 'telegram'",
        user_id, slug,
    )
    allowed_ids = [int(x) for x in ((existing or {}).get("allowed_user_ids") or [])]
    names_raw = (existing or {}).get("allowed_names") or {}
    names = json.loads(names_raw) if isinstance(names_raw, str) else dict(names_raw)

    resolved_owner = owner_tg_id if owner_tg_id is not None else (existing or {}).get("owner_tg_id")
    if owner_tg_id is not None:
        if owner_tg_id not in allowed_ids:
            allowed_ids.insert(0, owner_tg_id)
        if owner_name:
            names[str(owner_tg_id)] = owner_name

    enc = connections.encrypt(token)
    cid = f"bc_{uuid.uuid4().hex[:20]}"
    await db.ex(
        """
        INSERT INTO bot_channels
            (id, user_id, bot_id, platform, telegram_bot_id, owner_tg_id, username, token_enc,
             allowed_user_ids, allowed_names, pending_users, method, status, error)
        VALUES (%s, %s, %s, 'telegram', %s, %s, %s, %s, %s, %s::jsonb, '[]'::jsonb, %s, 'connected', NULL)
        ON CONFLICT (bot_id, platform) DO UPDATE SET
            user_id = excluded.user_id,
            telegram_bot_id = excluded.telegram_bot_id,
            owner_tg_id = COALESCE(excluded.owner_tg_id, bot_channels.owner_tg_id),
            username = excluded.username,
            token_enc = excluded.token_enc,
            allowed_user_ids = excluded.allowed_user_ids,
            allowed_names = excluded.allowed_names,
            method = excluded.method,
            status = 'connected',
            error = NULL,
            updated_at = now()
        """,
        cid, user_id, slug, tg_bot_id, resolved_owner, username.lstrip("@"),
        enc, allowed_ids, json.dumps(names), method,
    )
    _sync_profile_telegram_env(slug, token, allowed_ids)
    had_live_token = bool(existing and existing.get("status") == "connected" and existing.get("token_enc"))
    await trigger_hermes_rescan(slug, recycle=had_live_token)

    updated = await db.q1(
        "select * from bot_channels where user_id = %s and bot_id = %s and platform = 'telegram'",
        user_id, slug,
    )
    return _channel_view(updated)


async def connect_manual_token(
    user_id: str,
    slug: str,
    body: dict[str, Any],
    role: Optional[str] = None,
) -> dict[str, Any]:
    await _require_admin(user_id, slug, role)
    connections._fernet()
    raw_token = (body or {}).get("token")
    token = raw_token.strip() if isinstance(raw_token, str) else ""
    if not token or not _TOKEN_RE.match(token) or any(c.isspace() for c in token):
        raise ApiError(422, "Kunci bot tidak dikenali Telegram. Periksa lagi salinannya.")

    sc, data = await _tg_api(token, "getMe")
    if sc != 200 or not data.get("ok") or not isinstance(data.get("result"), dict):
        raise ApiError(422, "Kunci bot tidak dikenali Telegram. Periksa lagi salinannya.")

    bot_user = data["result"]
    tg_bot_id = int(bot_user["id"])
    username = str(bot_user.get("username") or "").lstrip("@")

    return await _activate_bot_token(
        user_id=user_id,
        slug=slug,
        token=token,
        tg_bot_id=tg_bot_id,
        username=username,
        method="manual",
        owner_tg_id=None,
        owner_name=None,
    )


async def _find_managed_pairing(
    creator_id: int,
    child_username: str,
    child_first_name: str,
) -> Optional[dict[str, Any]]:
    """Match an incoming `managed_bot` update to a pending pairing even when the user customized the username."""
    exact = await db.q1(
        "select * from telegram_pairings where lower(suggested_username) = lower(%s) "
        "and status = 'pending' and expires_at > now() order by created_at desc limit 1",
        child_username,
    )
    if exact:
        return exact

    active = await db.q(
        "select p.*, b.name as bot_name from telegram_pairings p "
        "left join bots b on b.id = p.bot_id "
        "where p.status = 'pending' and p.expires_at > now() order by p.created_at desc"
    )
    if not active:
        return None

    owner_rows = await db.q("select distinct user_id from bot_channels where owner_tg_id = %s", creator_id)
    known_users = {str(r["user_id"]) for r in owner_rows if r.get("user_id")}
    pool = [r for r in active if str(r.get("user_id")) in known_users] if known_users else list(active)
    if not pool:
        return None

    uname_l = child_username.lower()
    fname_l = child_first_name.strip().lower()

    def _matches_identity(row: dict[str, Any]) -> bool:
        bname = str(row.get("bot_name") or "").strip().lower()
        bid = str(row.get("bot_id") or "").strip().lower()
        return bool(
            (fname_l and bname and bname == fname_l)
            or (bid and (uname_l.startswith(f"{bid}_") or uname_l == f"{bid}bot"))
        )

    narrowed = [r for r in pool if _matches_identity(r)]
    if len(narrowed) == 1:
        return narrowed[0]
    if known_users and len(pool) == 1:
        return pool[0]
    return None


async def process_managed_bot_update(update_payload: dict[str, Any]) -> dict[str, Any]:
    """Handle Telegram Bot API 9.6 `managed_bot` update from @pegawai_ai_bot."""
    mb = update_payload.get("managed_bot")
    if not isinstance(mb, dict):
        return {"ok": True, "status": "ignored"}

    tg_user = mb.get("user") or {}
    tg_bot = mb.get("bot") or {}
    if not tg_user.get("id") or not tg_bot.get("id"):
        return {"ok": True, "status": "invalid_managed_bot_payload"}

    creator_id = int(tg_user["id"])
    creator_name = (
        " ".join(str(x).strip() for x in (tg_user.get("first_name"), tg_user.get("last_name")) if x)
        or str(tg_user.get("username") or creator_id)
    )
    child_bot_id = int(tg_bot["id"])
    child_username = str(tg_bot.get("username") or "").lstrip("@")
    child_first_name = str(tg_bot.get("first_name") or "").strip()
    if not child_username:
        return {"ok": True, "status": "missing_bot_username"}

    pairing = await _find_managed_pairing(creator_id, child_username, child_first_name)
    if not pairing:
        log.info("No active pairing matched managed bot @%s", child_username)
        return {"ok": True, "status": "pairing_not_found"}

    mgr_token = _manager_token()
    if not mgr_token:
        log.error("TELEGRAM_MANAGER_BOT_TOKEN not configured; cannot fetch token for managed bot %s", child_bot_id)
        return {"ok": False, "status": "manager_token_missing"}

    # Telegram Bot API 9.6 getManagedBotToken expects `user_id` = managed bot's Telegram ID (`managed_bot.bot.id`).
    sc, tok_res = await _tg_api(mgr_token, "getManagedBotToken", {"user_id": child_bot_id})
    child_token = str(tok_res.get("result") or "").strip() if (sc == 200 and tok_res.get("ok")) else ""
    if not child_token or not _TOKEN_RE.match(child_token):
        await db.ex(
            "update bot_channels set status = 'error', error = %s, updated_at = now() where bot_id = %s and platform = 'telegram'",
            "Gagal mengambil akses bot dari Telegram. Coba hubungkan ulang.",
            pairing["bot_id"],
        )
        return {"ok": False, "status": "token_fetch_failed"}

    await _activate_bot_token(
        user_id=pairing["user_id"],
        slug=pairing["bot_id"],
        token=child_token,
        tg_bot_id=child_bot_id,
        username=child_username,
        method="managed",
        owner_tg_id=creator_id,
        owner_name=creator_name,
    )
    await db.ex("update telegram_pairings set status = 'completed' where id = %s", pairing["id"])

    # Lock access on Telegram side too (owner retains access automatically per Bot API 9.6).
    try:
        await _tg_api(
            mgr_token,
            "setManagedBotAccessSettings",
            {"user_id": child_bot_id, "is_access_restricted": True, "added_user_ids": []},
        )
    except ApiError:
        log.warning("setManagedBotAccessSettings failed cleanly for child bot %s", child_bot_id)

    # Best-effort immediate greeting from the new child bot (Telegram may reject with 403 until user opens chat).
    try:
        bot_row = await bots.get_bot(pairing["user_id"], pairing["bot_id"])
        bot_label = str((bot_row or {}).get("name") or child_first_name or pairing["bot_id"]).strip()
        await _tg_api(
            child_token,
            "sendMessage",
            {
                "chat_id": creator_id,
                "text": (
                    f"Halo {creator_name}! Saya {bot_label} (@{child_username}), asisten AI Anda sudah aktif di Telegram.\n\n"
                    "Silakan kirim pesan atau pertanyaan Anda di sini."
                ),
            },
            timeout=5.0,
        )
    except ApiError:
        pass

    return {"ok": True, "status": "managed_bot_connected", "bot_id": pairing["bot_id"], "username": child_username}


def _parse_user_ids(raw_ids: Any) -> list[int]:
    if not isinstance(raw_ids, list) or len(raw_ids) > MAX_ALLOWED_USERS:
        raise ApiError(400, f"Daftar user_ids maksimal {MAX_ALLOWED_USERS} ID Telegram.")
    out: list[int] = []
    seen: set[int] = set()
    for x in raw_ids:
        if isinstance(x, bool):
            raise ApiError(400, "ID Telegram tidak valid.")
        try:
            val = int(str(x).strip())
        except ValueError:
            raise ApiError(400, "ID Telegram harus berupa angka (5–15 digit).")
        if not (10_000 <= val <= 999_999_999_999_999):
            raise ApiError(400, "ID Telegram harus berisi 5–15 digit angka.")
        if val not in seen:
            seen.add(val)
            out.append(val)
    return out


async def set_allowed_users(
    user_id: str,
    slug: str,
    body: dict[str, Any],
    role: Optional[str] = None,
) -> dict[str, Any]:
    await _require_admin(user_id, slug, role)
    row = await db.q1(
        "select * from bot_channels where user_id = %s and bot_id = %s and platform = 'telegram'",
        user_id, slug,
    )
    if not row or not row.get("token_enc"):
        raise ApiError(404, "Telegram belum dihubungkan ke pegawai ini.")

    parsed = _parse_user_ids((body or {}).get("user_ids"))
    owner_tg_id = row.get("owner_tg_id")
    if owner_tg_id is not None:
        owner_int = int(owner_tg_id)
        if owner_int not in parsed:
            parsed.insert(0, owner_int)

    await db.ex(
        "update bot_channels set allowed_user_ids = %s, updated_at = now() where user_id = %s and bot_id = %s and platform = 'telegram'",
        parsed, user_id, slug,
    )

    token = connections.decrypt(row["token_enc"])
    _sync_profile_telegram_env(slug, token, parsed)

    if row.get("method") == "managed" and row.get("telegram_bot_id") and _manager_token():
        extra_ids = [uid for uid in parsed if owner_tg_id is None or uid != int(owner_tg_id)][:10]
        try:
            await _tg_api(
                _manager_token(),
                "setManagedBotAccessSettings",
                {
                    "user_id": int(row["telegram_bot_id"]),
                    "is_access_restricted": True,
                    "added_user_ids": extra_ids,
                },
            )
        except ApiError:
            log.warning("setManagedBotAccessSettings sync failed for %s", slug)

    await trigger_hermes_rescan()
    updated = await db.q1(
        "select * from bot_channels where user_id = %s and bot_id = %s and platform = 'telegram'",
        user_id, slug,
    )
    return _channel_view(updated)


async def disconnect(user_id: str, slug: str, role: Optional[str] = None) -> None:
    await _require_admin(user_id, slug, role)
    await db.ex("update telegram_pairings set status = 'cancelled' where user_id = %s and bot_id = %s and status = 'pending'", user_id, slug)
    await db.ex("delete from bot_channels where user_id = %s and bot_id = %s and platform = 'telegram'", user_id, slug)
    _sync_profile_telegram_env(slug, None, [])
    await trigger_hermes_rescan(slug, recycle=True)
