"""Tests for R4 User-Owned AI Accounts: BYOK validation, OpenRouter OAuth PKCE, Fernet encryption,
Hermes profile `.env` syncing & disconnect reset, per-(user_id, bot_id) model catalog cache isolation,
and strict cross-tenant isolation.
"""
import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
import respx
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient

from bff import ai_accounts, auth, config, db, hermes, settings
from bff.main import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def ai_env(tmp_path, monkeypatch):
    hermes_home = tmp_path / "hermes"
    for slug in ("siti", "vina", "bot_b"):
        pdir = hermes_home / "profiles" / slug
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "config.yaml").write_text("agent:\n  reasoning_effort: medium\n", encoding="utf-8")
        (pdir / ".env").write_text("API_SERVER_KEY=srv-secret-123\nMCP_PEGAWAI_API_KEY=mcp-secret-456\n", encoding="utf-8")

    monkeypatch.setattr(config, "HERMES_HOME", hermes_home)
    monkeypatch.setattr(config, "CONNECTIONS_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(config, "PUBLIC_BASE_URL", "http://localhost:5173")
    settings.invalidate_model_cache()

    state = {
        "users": {
            "user_a": {"id": "user_a", "email": "a@colorbox.co.id", "role": "owner", "name": "Owner A", "is_active": True, "token_version": 0},
            "user_b": {"id": "user_b", "email": "b@other.co.id", "role": "owner", "name": "Owner B", "is_active": True, "token_version": 0},
        },
        "bots": {
            "siti": {"id": "siti", "user_id": "user_a", "name": "Siti", "model": None, "provider": None, "builtin": True, "created_at": 1, "deleted_at": None},
            "vina": {"id": "vina", "user_id": "user_a", "name": "Vina", "model": "gpt-4o", "provider": "openai", "builtin": True, "created_at": 2, "deleted_at": None},
            "bot_b": {"id": "bot_b", "user_id": "user_b", "name": "Bot B", "model": "claude-sonnet", "provider": "anthropic", "builtin": False, "created_at": 3, "deleted_at": None},
        },
        "ai_credentials": {},  # (user_id, provider) -> row dict
        "oauth_states": {},    # state_hash -> row dict
    }

    async def fake_load_user(payload):
        uid = payload.get("sub")
        u = state["users"].get(uid)
        if not u:
            raise auth.ApiError(401, "Akun Anda tidak ditemukan.")
        return dict(u)

    monkeypatch.setattr(auth, "load_user_for_token", fake_load_user)

    async def fake_q(sql, *params):
        s = " ".join(sql.lower().split())
        if "from ai_credentials where user_id = %s and status = 'ok'" in s:
            uid = params[0]
            return [dict(r) for r in state["ai_credentials"].values() if r["user_id"] == uid and r["status"] == "ok"]
        if "from ai_credentials where user_id = %s" in s:
            uid = params[0]
            return [dict(r) for r in state["ai_credentials"].values() if r["user_id"] == uid]
        if "select id from bots where user_id = %s and deleted_at is null" in s:
            uid = params[0]
            return [{"id": b["id"]} for b in state["bots"].values() if b["user_id"] == uid and not b["deleted_at"]]
        if "from plans order by sort" in s:
            # The catalog decorates each model with the workspace's plan tiers (models_catalog.decorate).
            return [
                {"id": "starter", "name": "Starter", "allowed_model_tiers": ["fast"]},
                {"id": "pro", "name": "Pro", "allowed_model_tiers": ["fast", "balanced"]},
                {"id": "bisnis", "name": "Bisnis", "allowed_model_tiers": ["fast", "balanced", "advanced"]},
            ]
        return []

    async def fake_q1(sql, *params):
        s = " ".join(sql.lower().split())
        if "from users u left join workspaces w" in s:
            return {"id": "pro", "name": "Pro", "allowed_model_tiers": ["fast", "balanced"]}
        if "from bots where id = %s and user_id = %s and deleted_at is null" in s:
            bid, uid = params[0], params[1]
            b = state["bots"].get(bid)
            return dict(b) if b and b["user_id"] == uid and not b["deleted_at"] else None
        if "from bots where user_id = %s and deleted_at is null" in s:
            uid = params[0]
            cands = [b for b in state["bots"].values() if b["user_id"] == uid and not b["deleted_at"]]
            cands.sort(key=lambda b: (not b["builtin"], b["created_at"]))
            return {"id": cands[0]["id"]} if cands else None
        if "from ai_credentials where user_id = %s and provider = %s" in s:
            uid, prov = params[0], params[1]
            r = state["ai_credentials"].get((uid, prov))
            return dict(r) if r else None
        if "delete from oauth_states where state_hash = %s returning *" in s:
            return state["oauth_states"].pop(params[0], None)
        return None

    async def fake_ex(sql, *params):
        s = " ".join(sql.lower().split())
        if "insert into ai_credentials" in s:
            cid, uid, prov, method, label, enc, last4 = params
            now = datetime.now(timezone.utc)
            row = state["ai_credentials"].get((uid, prov), {"created_at": now})
            row.update({
                "id": cid, "user_id": uid, "provider": prov, "method": method, "label": label,
                "secret_enc": enc, "last4": last4, "status": "ok", "checked_at": now, "updated_at": now,
            })
            state["ai_credentials"][(uid, prov)] = row
        elif "update ai_credentials set status = %s" in s:
            status, uid, prov = params
            if (uid, prov) in state["ai_credentials"]:
                state["ai_credentials"][(uid, prov)]["status"] = status
                state["ai_credentials"][(uid, prov)]["checked_at"] = datetime.now(timezone.utc)
        elif "delete from ai_credentials where user_id = %s and provider = %s" in s:
            uid, prov = params
            state["ai_credentials"].pop((uid, prov), None)
        elif "update bots set model = null, provider = null" in s:
            uid, slugs = params[0], {str(x).lower() for x in params[1]}
            for b in state["bots"].values():
                if b["user_id"] == uid and not b["deleted_at"] and (b.get("provider") or "").lower() in slugs:
                    b["model"] = None
                    b["provider"] = None
        elif "delete from oauth_states where expires_at < now()" in s:
            now = datetime.now(timezone.utc)
            for k in [k for k, v in state["oauth_states"].items() if v["expires_at"] < now]:
                state["oauth_states"].pop(k, None)
        elif "insert into oauth_states" in s:
            sh, uid, prov, verifier, exp = params
            state["oauth_states"][sh] = {"state_hash": sh, "user_id": uid, "provider": prov, "verifier": verifier, "expires_at": exp}
        return None

    monkeypatch.setattr(db, "q", fake_q)
    monkeypatch.setattr(db, "q1", fake_q1)
    monkeypatch.setattr(db, "ex", fake_ex)

    return {
        "hermes_home": hermes_home,
        "state": state,
        "token_a": auth.create_token("user_a", "a@colorbox.co.id"),
        "token_b": auth.create_token("user_b", "b@other.co.id"),
    }


def _env_text(ai_env, slug: str) -> str:
    return (ai_env["hermes_home"] / "profiles" / slug / ".env").read_text(encoding="utf-8")


# ---------- 1. Listing & compliance ----------

@pytest.mark.anyio
async def test_ai_accounts_list_and_unavailable_restrictions(ai_env):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_unauth = await client.get("/api/ai-accounts")
        assert r_unauth.status_code == 401

        r = await client.get("/api/ai-accounts", headers={"Authorization": f"Bearer {ai_env['token_a']}"})
        assert r.status_code == 200
        provs = {p["id"]: p for p in r.json()["providers"]}
        assert set(ai_accounts.PROVIDERS).issubset(provs)
        for pid in ("claude-subscription", "chatgpt-subscription", "copilot"):
            assert provs[pid]["available"] is False
            assert "Belum tersedia" in provs[pid]["reason"]
        assert provs["openrouter"]["method"] == "oauth"
        assert provs["opencode-zen"]["connected"] is False

        # Connecting unavailable or unknown providers must be rejected
        r_sub = await client.post(
            "/api/ai-accounts/claude-subscription",
            json={"api_key": "sk-ant-something1234"},
            headers={"Authorization": f"Bearer {ai_env['token_a']}"},
        )
        assert r_sub.status_code == 400
        assert "Belum tersedia" in r_sub.json()["error"]

        r_unknown = await client.post(
            "/api/ai-accounts/nonexistent-provider",
            json={"api_key": "sk-something1234"},
            headers={"Authorization": f"Bearer {ai_env['token_a']}"},
        )
        assert r_unknown.status_code == 404


# ---------- 2. BYOK validation, encrypted storage, .env sync, disconnect reset ----------

@pytest.mark.anyio
async def test_byok_verify_encrypt_sync_test_and_disconnect(ai_env):
    secret_zen = "oc_zen_live_secret_token_9876"
    secret_openai = "sk-proj-openai-live-4321"

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        headers_a = {"Authorization": f"Bearer {ai_env['token_a']}"}
        headers_b = {"Authorization": f"Bearer {ai_env['token_b']}"}

        # Reject invalid/newline secret cleanly without network call
        r_nl = await client.post("/api/ai-accounts/opencode-zen", json={"api_key": "bad\nOTHER=1"}, headers=headers_a)
        assert r_nl.status_code == 400

        # Invalid key rejected by upstream -> 422 and nothing saved
        with respx.mock(assert_all_called=True) as mock:
            mock.get("https://opencode.ai/zen/v1/models").respond(401, json={"error": "unauthorized"})
            r_bad = await client.post("/api/ai-accounts/opencode-zen", json={"api_key": "oc_bad_key_12345"}, headers=headers_a)
        assert r_bad.status_code == 422
        assert "Kunci tidak diterima" in r_bad.json()["error"]
        assert ("user_a", "opencode-zen") not in ai_env["state"]["ai_credentials"]
        assert "OPENCODE_ZEN_API_KEY" not in _env_text(ai_env, "siti")

        # Valid OpenCode Zen + OpenAI keys -> verified, encrypted, synced ONLY to user_a profiles
        with respx.mock(assert_all_called=True) as mock:
            mock.get("https://opencode.ai/zen/v1/models").respond(200, json={"data": []})
            r_ok_zen = await client.post("/api/ai-accounts/opencode-zen", json={"api_key": secret_zen}, headers=headers_a)
            mock.get("https://api.openai.com/v1/models").respond(200, json={"data": []})
            r_ok_oai = await client.post("/api/ai-accounts/openai", json={"api_key": secret_openai}, headers=headers_a)

        assert r_ok_zen.status_code == 200 and r_ok_zen.json() == {"status": "ok", "last4": "9876", "provider": "opencode-zen"}
        assert r_ok_oai.status_code == 200 and r_ok_oai.json() == {"status": "ok", "last4": "4321", "provider": "openai"}

        # Never stored in plaintext; never echoed back on GET /api/ai-accounts; user_b untouched
        stored = ai_env["state"]["ai_credentials"][("user_a", "opencode-zen")]
        assert stored["secret_enc"] != secret_zen
        r_list_a = await client.get("/api/ai-accounts", headers=headers_a)
        assert secret_zen not in r_list_a.text and secret_openai not in r_list_a.text
        provs_a = {p["id"]: p for p in r_list_a.json()["providers"]}
        assert provs_a["opencode-zen"]["connected"] is True and provs_a["opencode-zen"]["last4"] == "9876"

        r_list_b = await client.get("/api/ai-accounts", headers=headers_b)
        assert {p["id"]: p for p in r_list_b.json()["providers"]}["opencode-zen"]["connected"] is False

        # .env written for ALL user_a bots while keeping existing keys; user_b's .env untouched
        for slug in ("siti", "vina"):
            env_t = _env_text(ai_env, slug)
            assert f"OPENCODE_ZEN_API_KEY={secret_zen}" in env_t
            assert f"OPENAI_API_KEY={secret_openai}" in env_t
            assert "API_SERVER_KEY=srv-secret-123" in env_t
        assert "OPENCODE_ZEN_API_KEY" not in _env_text(ai_env, "bot_b")
        assert "OPENAI_API_KEY" not in _env_text(ai_env, "bot_b")

        # POST /api/ai-accounts/{provider}/test marks status='invalid' if revoked
        with respx.mock(assert_all_called=True) as mock:
            mock.get("https://opencode.ai/zen/v1/models").respond(401)
            r_retest = await client.post("/api/ai-accounts/opencode-zen/test", headers=headers_a)
        assert r_retest.status_code == 200 and r_retest.json()["status"] == "invalid"
        assert ai_env["state"]["ai_credentials"][("user_a", "opencode-zen")]["status"] == "invalid"

        # Disconnect OpenAI removes OPENAI_API_KEY from .env, keeps OPENCODE_ZEN_API_KEY, resets Vina's openai model to default
        r_del = await client.delete("/api/ai-accounts/openai", headers=headers_a)
        assert r_del.status_code == 204
        assert "OPENAI_API_KEY" not in _env_text(ai_env, "vina")
        assert f"OPENCODE_ZEN_API_KEY={secret_zen}" in _env_text(ai_env, "vina")
        assert ai_env["state"]["bots"]["vina"]["model"] is None
        assert ai_env["state"]["bots"]["vina"]["provider"] is None
        # User B's bot model must stay completely untouched
        assert ai_env["state"]["bots"]["bot_b"]["provider"] == "anthropic"


# ---------- 3. OpenRouter OAuth PKCE flow ----------

@pytest.mark.anyio
async def test_openrouter_oauth_pkce_flow(ai_env):
    or_key = "sk-or-v1-userownedopenrouterkey1234"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_start = await client.get("/api/ai-accounts/openrouter/start", headers={"Authorization": f"Bearer {ai_env['token_a']}"})
        assert r_start.status_code == 200
        auth_url = r_start.json()["url"]
        q_outer = parse_qs(urlsplit(auth_url).query)
        cb_url = q_outer["callback_url"][0]
        state_val = parse_qs(urlsplit(cb_url).query)["state"][0]
        assert q_outer["code_challenge_method"][0] == "S256"

        # Valid exchange creates credential, syncs .env, redirects to #/pengaturan/akun-ai, consumes single-use state
        with respx.mock(assert_all_called=True) as mock:
            mock.post(ai_accounts.OPENROUTER_EXCHANGE_URL).respond(200, json={"key": or_key})
            r_cb = await client.get(f"/api/ai-accounts/openrouter/callback?code=or_code_1&state={state_val}", follow_redirects=False)

        assert r_cb.status_code == 303
        assert "#/pengaturan/akun-ai" in r_cb.headers["location"]
        assert "connect=ok" in r_cb.headers["location"]
        assert f"OPENROUTER_API_KEY={or_key}" in _env_text(ai_env, "siti")
        assert ai_env["state"]["ai_credentials"][("user_a", "openrouter")]["last4"] == "1234"

        # Replay with the same state fails cleanly with reason=state
        r_replay = await client.get(f"/api/ai-accounts/openrouter/callback?code=or_code_1&state={state_val}", follow_redirects=False)
        assert r_replay.status_code == 303
        assert "reason=state" in r_replay.headers["location"]


# ---------- 4. Per-(user_id, bot_id) model catalog cache isolation ----------

@pytest.mark.anyio
async def test_model_catalog_cache_isolated_per_user_and_bot(ai_env, monkeypatch):
    calls: list[str] = []

    async def fake_hermes_call(bot_id: str, method: str, path: str, **_kw):
        calls.append(bot_id)
        if bot_id == "siti":
            data = {
                "model": "qwen3.8-flash",
                "provider": "opencode-zen",
                "providers": [
                    {"slug": "opencode-zen", "name": "OpenCode Zen", "authenticated": True, "models": ["qwen3.8-flash"]},
                    {"slug": "openrouter", "name": "OpenRouter", "authenticated": True, "models": ["openai/gpt-4.1"]},
                ],
            }
        elif bot_id == "vina":
            data = {
                "model": "qwen3.8-max",
                "provider": "opencode-zen",
                "providers": [
                    {"slug": "opencode-zen", "name": "OpenCode Zen", "authenticated": True, "models": ["qwen3.8-max"]},
                ],
            }
        else:
            data = {
                "model": "claude-haiku",
                "provider": "anthropic",
                "providers": [
                    {"slug": "anthropic", "name": "Anthropic", "authenticated": True, "models": ["claude-haiku"]},
                ],
            }
        return httpx.Response(200, json=data)

    monkeypatch.setattr(hermes, "call", fake_hermes_call)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        ha = {"Authorization": f"Bearer {ai_env['token_a']}"}
        hb = {"Authorization": f"Bearer {ai_env['token_b']}"}

        # User A's Siti vs User A's Vina use separate cache keys (?bot= and ?bot_id= both work), and User B gets User B's catalog
        ra_siti = await client.get("/api/model/options?bot=siti", headers=ha)
        ra_vina = await client.get("/api/models?bot=vina", headers=ha)
        rb = await client.get("/api/model/options", headers=hb)
        assert ra_siti.status_code == 200 and ra_siti.json()["default"]["model"] == "qwen3.8-flash"
        assert ra_vina.status_code == 200 and ra_vina.json()["default"]["model"] == "qwen3.8-max"
        assert rb.status_code == 200 and rb.json()["default"]["provider"] == "anthropic"
        assert [p["slug"] for p in rb.json()["providers"]] == ["anthropic"]
        assert rb.json()["providers"][0]["own"] is False
        assert calls == ["siti", "vina", "bot_b"]

        # Repeated calls hit per-(user_id, bot_id) cache without calling Hermes again
        ra_siti_2 = await client.get("/api/models?bot=siti", headers=ha)
        assert ra_siti_2.json()["default"]["model"] == "qwen3.8-flash"
        assert calls == ["siti", "vina", "bot_b"]

        # Own connected provider carries own=True (gap G7)
        with respx.mock:
            respx.get("https://opencode.ai/zen/v1/models").respond(200, json={"data": []})
            await client.post("/api/ai-accounts/opencode-zen", json={"api_key": "oc_zen_own_123456"}, headers=ha)
        ra_siti_own = await client.get("/api/models?bot=siti", headers=ha)
        by_slug = {p["slug"]: p for p in ra_siti_own.json()["providers"]}
        assert by_slug["opencode-zen"]["own"] is True and by_slug["openrouter"]["own"] is False

        # Cross-tenant bot_id rejected with 404
        r_cross = await client.get("/api/model/options?bot_id=siti", headers=hb)
        assert r_cross.status_code == 404

        # Disconnecting an AI account invalidates User A's cache without clearing User B's cache
        await client.delete("/api/ai-accounts/openai", headers=ha)
        await client.get("/api/model/options?bot_id=siti", headers=ha)
        await client.get("/api/model/options?bot_id=bot_b", headers=hb)
        assert calls == ["siti", "vina", "bot_b", "siti", "siti"]
