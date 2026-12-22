"""Tests for R3 Per-Agent Telegram Bots: Managed Bots (Bot API 9.6), @BotFather manual token fallback,
`.env` sync + Telegram toolset hardening, allowed_user_ids control, dead-token error detection,
`source=telegram` web history adoption, and cross-tenant / staff role isolation.
"""
import json
import re
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
import respx
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient
from ruamel.yaml import YAML

from bff import auth, bot_channels, bots, config, db, harden, hermes
from bff.main import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def tg_env(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "COLORBOX_TENANT", "user_a")  # these fixtures model the Colorbox workspace
    hermes_home = tmp_path / "hermes"
    for slug in ("siti", "bram", "staffbot"):
        pdir = hermes_home / "profiles" / slug
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / ".env").write_text("API_SERVER_KEY=keep-srv-secret\n", encoding="utf-8")
        (pdir / "config.yaml").write_text(
            "platform_toolsets:\n"
            "  api_server:\n"
            "  - web\n"
            "  - vision\n"
            "  - clarify\n"
            "  telegram:\n"
            "  - hermes-telegram\n",
            encoding="utf-8",
        )

    monkeypatch.setattr(config, "HERMES_HOME", hermes_home)
    monkeypatch.setattr(config, "CONNECTIONS_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(config, "TELEGRAM_MANAGER_BOT_TOKEN", "999000111:AAGManagerDummySecretTokenValue123456")
    monkeypatch.setattr(config, "TELEGRAM_MANAGER_BOT_USERNAME", "pegawai_ai_bot")
    monkeypatch.setattr(config, "TELEGRAM_MANAGER_WEBHOOK_SECRET", "mgr-secret-xyz")

    state = {
        "users": {
            "user_a": {"id": "user_a", "email": "a@colorbox.co.id", "role": "owner", "name": "Owner A", "is_active": True, "token_version": 0},
            "staff_a": {"id": "staff_a", "email": "cs@colorbox.co.id", "role": "member", "name": "Staf A", "is_active": True, "token_version": 0},
            "user_b": {"id": "user_b", "email": "b@other.co.id", "role": "owner", "name": "Owner B", "is_active": True, "token_version": 0},
        },
        "bots": {
            "siti": {"id": "siti", "user_id": "user_a", "name": "Siti", "role": "CS", "team": "customer_support", "color": "teal", "builtin": True, "deleted_at": None},
            "bram": {"id": "bram", "user_id": "user_a", "name": "Bram", "role": "Copywriter", "team": "marketing", "color": "sky", "builtin": True, "deleted_at": None},
            "staffbot": {"id": "staffbot", "user_id": "staff_a", "name": "Bot Staf", "role": "CS", "team": "customer_support", "color": "amber", "builtin": False, "deleted_at": None},
        },
        "bot_channels": {},       # (bot_id, 'telegram') -> row
        "telegram_pairings": {},  # id -> row
        "chat_sessions": {},      # session_id -> {session_id, user_id, bot_id}
    }

    async def fake_load_user(payload):
        uid = payload.get("sub")
        u = state["users"].get(uid)
        if not u:
            raise auth.ApiError(401, "Akun Anda tidak ditemukan.")
        return dict(u)

    monkeypatch.setattr(auth, "load_user_for_token", fake_load_user)
    monkeypatch.setattr(bot_channels, "_trigger_hermes_rescan_sync", lambda: {"ok": True})

    async def fake_q1(sql, *params):
        s = " ".join(sql.lower().split())
        if "from bots where id = %s and user_id = %s and deleted_at is null" in s:
            bid, uid = params
            b = state["bots"].get(bid)
            return dict(b) if b and b["user_id"] == uid else None
        if "select role from users where id = %s" in s:
            u = state["users"].get(params[0])
            return {"role": u["role"]} if u else None
        if "from bot_channels where user_id = %s and bot_id = %s and platform = 'telegram'" in s:
            r = state["bot_channels"].get((params[1], "telegram"))
            return dict(r) if r and r["user_id"] == params[0] else None
        if "select bot_id from bot_channels where telegram_bot_id = %s and bot_id <> %s and status = 'connected'" in s:
            tg_id, exclude_bid = int(params[0]), params[1]
            for (bid, _), r in state["bot_channels"].items():
                if bid != exclude_bid and r.get("status") == "connected" and r.get("telegram_bot_id") == tg_id:
                    return {"bot_id": bid}
            return None
        if "from telegram_pairings where user_id = %s and bot_id = %s and status = 'pending'" in s:
            uid, bid = params
            now = datetime.now(timezone.utc)
            cands = [dict(p) for p in state["telegram_pairings"].values()
                     if p["user_id"] == uid and p["bot_id"] == bid and p["status"] == "pending" and p["expires_at"] > now]
            cands.sort(key=lambda p: p["created_at"], reverse=True)
            return cands[0] if cands else None
        if "from telegram_pairings where lower(suggested_username) = lower(%s)" in s:
            uname = str(params[0]).lower()
            now = datetime.now(timezone.utc)
            cands = [dict(p) for p in state["telegram_pairings"].values()
                     if p["suggested_username"].lower() == uname and p["status"] == "pending" and p["expires_at"] > now]
            cands.sort(key=lambda p: p["created_at"], reverse=True)
            return cands[0] if cands else None
        return None

    async def fake_q(sql, *params):
        s = " ".join(sql.lower().split())
        if "select id, user_id from bots where deleted_at is null" in s:
            return [{"id": b["id"], "user_id": b["user_id"]} for b in state["bots"].values()]
        if "select session_id from chat_sessions where user_id = %s and bot_id = %s" in s:
            uid, bid, ids = params
            return [{"session_id": sid} for sid, v in state["chat_sessions"].items() if v["user_id"] == uid and v["bot_id"] == bid and sid in ids]
        if "from telegram_pairings p" in s and "status = 'pending'" in s:
            now = datetime.now(timezone.utc)
            out = []
            for p in state["telegram_pairings"].values():
                if p["status"] == "pending" and p["expires_at"] > now:
                    row = dict(p)
                    b = state["bots"].get(p["bot_id"])
                    row["bot_name"] = b["name"] if b else None
                    out.append(row)
            out.sort(key=lambda r: r["created_at"], reverse=True)
            return out
        if "select distinct user_id from bot_channels where owner_tg_id = %s" in s:
            cid = int(params[0])
            seen_u = {r["user_id"] for r in state["bot_channels"].values() if r.get("owner_tg_id") == cid and r.get("user_id")}
            return [{"user_id": u} for u in seen_u]
        return []

    async def fake_ex(sql, *params):
        s = " ".join(sql.lower().split())
        if "insert into telegram_pairings" in s:
            pid, uid, bid, sug, mgr, exp = params
            state["telegram_pairings"][pid] = {
                "id": pid, "user_id": uid, "bot_id": bid, "suggested_username": sug,
                "manager_username": mgr, "status": "pending", "expires_at": exp, "created_at": datetime.now(timezone.utc),
            }
        elif "update telegram_pairings set status = 'cancelled' where bot_id = %s and user_id = %s" in s:
            bid, uid = params
            for p in state["telegram_pairings"].values():
                if p["bot_id"] == bid and p["user_id"] == uid and p["status"] == "pending":
                    p["status"] = "cancelled"
        elif "update telegram_pairings set status = 'cancelled' where user_id = %s and bot_id = %s" in s:
            uid, bid = params
            for p in state["telegram_pairings"].values():
                if p["bot_id"] == bid and p["user_id"] == uid and p["status"] == "pending":
                    p["status"] = "cancelled"
        elif "update telegram_pairings set status = 'completed' where id = %s" in s:
            if params[0] in state["telegram_pairings"]:
                state["telegram_pairings"][params[0]]["status"] = "completed"
        elif "insert into bot_channels (id, user_id, bot_id, platform, method, status, error)" in s:
            cid, uid, bid = params
            cur = state["bot_channels"].get((bid, "telegram"))
            if cur and cur["status"] == "connected":
                cur["user_id"] = uid
            else:
                state["bot_channels"][(bid, "telegram")] = {
                    "id": cid, "user_id": uid, "bot_id": bid, "platform": "telegram",
                    "telegram_bot_id": None, "owner_tg_id": None, "username": None, "token_enc": None,
                    "allowed_user_ids": [], "allowed_names": {}, "pending_users": [],
                    "method": "managed", "status": "pending", "error": None,
                }
        elif "insert into bot_channels" in s and "telegram_bot_id" in s:
            cid, uid, bid, tg_bot_id, owner_tg, uname, enc, allowed, names_json, method = params
            cur = state["bot_channels"].get((bid, "telegram")) or {}
            state["bot_channels"][(bid, "telegram")] = {
                "id": cid, "user_id": uid, "bot_id": bid, "platform": "telegram",
                "telegram_bot_id": tg_bot_id,
                "owner_tg_id": owner_tg if owner_tg is not None else cur.get("owner_tg_id"),
                "username": uname, "token_enc": enc,
                "allowed_user_ids": list(allowed), "allowed_names": json.loads(names_json),
                "pending_users": [], "method": method, "status": "connected", "error": None,
            }
        elif "update bot_channels set allowed_user_ids = %s" in s:
            parsed, uid, bid = params
            r = state["bot_channels"].get((bid, "telegram"))
            if r and r["user_id"] == uid:
                r["allowed_user_ids"] = list(parsed)
        elif "update bot_channels set status = 'error', error = %s" in s:
            err, bid = params
            r = state["bot_channels"].get((bid, "telegram"))
            if r:
                r["status"] = "error"
                r["error"] = err
        elif "delete from bot_channels where user_id = %s and bot_id = %s" in s:
            uid, bid = params
            r = state["bot_channels"].get((bid, "telegram"))
            if r and r["user_id"] == uid:
                state["bot_channels"].pop((bid, "telegram"), None)
        elif "insert into chat_sessions" in s:
            sids, uid, bid, created_by = params
            for sid in sids:
                state["chat_sessions"].setdefault(sid, {"session_id": sid, "user_id": uid, "bot_id": bid,
                                                        "created_by": created_by})
        return None

    monkeypatch.setattr(db, "q1", fake_q1)
    monkeypatch.setattr(db, "q", fake_q)
    monkeypatch.setattr(db, "ex", fake_ex)

    return {
        "hermes_home": hermes_home,
        "state": state,
        "hdr": lambda uid: {"Authorization": f"Bearer {auth.create_token(uid, state['users'][uid]['email'])}"},
    }


def _env(tg_env, slug: str) -> str:
    return (tg_env["hermes_home"] / "profiles" / slug / ".env").read_text(encoding="utf-8")


@pytest.mark.anyio
async def test_managed_bots_full_lifecycle_env_hardening_and_allowlist(tg_env):
    owner_h = tg_env["hdr"]("user_a")
    child_token = "811223344:AAGChildSitiBotSecretTokenValue987654"

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Features advertises telegram=True
        r_feat = await client.get("/api/features", headers=owner_h)
        assert r_feat.status_code == 200 and r_feat.json()["telegram"] is True

        # 1. Start pairing -> link, qr_text, valid 5..32 char username ending in _bot
        r_start = await client.post("/api/agents/siti/telegram/start", headers=owner_h)
        assert r_start.status_code == 200
        pairing = r_start.json()
        assert pairing["link"].startswith("https://t.me/newbot/pegawai_ai_bot/")
        assert pairing["qr_text"] == pairing["link"]
        sug_username = urlsplit(pairing["link"]).path.strip("/").split("/")[-1]
        assert 5 <= len(sug_username) <= 32 and sug_username.endswith("bot")
        assert parse_qs(urlsplit(pairing["link"]).query)["name"][0] == "Siti"

        # GET while pending includes pairing link
        r_pending = await client.get("/api/agents/siti/telegram", headers=owner_h)
        assert r_pending.status_code == 200 and r_pending.json()["status"] == "pending"
        assert r_pending.json()["pairing"]["pairing_id"] == pairing["pairing_id"]

        # 2. Bad webhook secret rejected 401
        r_bad_wh = await client.post(
            "/api/telegram/manager-webhook",
            json={"update_id": 1, "managed_bot": {}},
            headers={"X-Telegram-Bot-Api-Secret-Token": "wrong-secret"},
        )
        assert r_bad_wh.status_code == 401

        # 3. ManagedBotUpdated arrives: getManagedBotToken uses child_bot_id (811223344), NEVER creator_id (555111222)!
        captured_calls = []
        with respx.mock(assert_all_called=True) as mock:
            def _get_tok(request):
                body = json.loads(request.content)
                captured_calls.append(("getManagedBotToken", body))
                return httpx.Response(200, json={"ok": True, "result": child_token})

            def _set_acc(request):
                body = json.loads(request.content)
                captured_calls.append(("setManagedBotAccessSettings", body))
                return httpx.Response(200, json={"ok": True, "result": True})

            mock.post(f"https://api.telegram.org/bot{config.TELEGRAM_MANAGER_BOT_TOKEN}/getManagedBotToken").mock(side_effect=_get_tok)
            mock.post(f"https://api.telegram.org/bot{config.TELEGRAM_MANAGER_BOT_TOKEN}/setManagedBotAccessSettings").mock(side_effect=_set_acc)
            mock.post(f"https://api.telegram.org/bot{child_token}/sendMessage").respond(200, json={"ok": True, "result": {"message_id": 1}})

            r_wh = await client.post(
                "/api/telegram/manager-webhook",
                json={
                    "update_id": 5001,
                    "managed_bot": {
                        "user": {"id": 555111222, "first_name": "Faiz", "last_name": "F"},
                        "bot": {"id": 811223344, "username": sug_username, "first_name": "Siti"},
                    },
                },
                headers={"X-Telegram-Bot-Api-Secret-Token": "mgr-secret-xyz"},
            )
        assert r_wh.status_code == 200 and r_wh.json()["status"] == "managed_bot_connected"
        assert captured_calls[0] == ("getManagedBotToken", {"user_id": 811223344})
        assert captured_calls[1][0] == "setManagedBotAccessSettings"

        # Token encrypted in DB, written to siti/.env ONLY, hardened platform_toolsets.telegram
        stored = tg_env["state"]["bot_channels"][("siti", "telegram")]
        assert stored["token_enc"] != child_token
        assert f"TELEGRAM_BOT_TOKEN={child_token}" in _env(tg_env, "siti")
        assert "TELEGRAM_ALLOWED_USERS=555111222" in _env(tg_env, "siti")
        assert "API_SERVER_KEY=keep-srv-secret" in _env(tg_env, "siti")
        assert "TELEGRAM_BOT_TOKEN" not in _env(tg_env, "bram")

        cfg = YAML().load((tg_env["hermes_home"] / "profiles" / "siti" / "config.yaml").read_text(encoding="utf-8"))
        assert "hermes-telegram" not in cfg["platform_toolsets"]["telegram"]
        assert "clarify" in cfg["platform_toolsets"]["telegram"]
        assert cfg["approvals"]["mode"] == "manual"
        hook_dir = tg_env["hermes_home"] / "profiles" / "siti" / "hooks" / "telegram-start"
        assert (hook_dir / "HOOK.yaml").is_file() and (hook_dir / "handler.py").is_file()

        # 4. GET connected checks health (200 getMe) and NEVER echoes token
        with respx.mock(assert_all_called=True) as mock:
            mock.get(f"https://api.telegram.org/bot{child_token}/getMe").respond(200, json={"ok": True, "result": {"id": 811223344}})
            r_conn = await client.get("/api/agents/siti/telegram", headers=owner_h)
        assert r_conn.status_code == 200
        info = r_conn.json()
        assert info["status"] == "connected"
        assert info["username"] == sug_username
        assert info["allowed"] == [{"id": "555111222", "name": "Faiz F", "owner": True}]
        assert child_token not in r_conn.text

        # 5. PUT allowed adds staff ID while preserving owner & syncing both .env and setManagedBotAccessSettings
        with respx.mock(assert_all_called=True) as mock:
            def _sync_acc(request):
                body = json.loads(request.content)
                assert body == {"user_id": 811223344, "is_access_restricted": True, "added_user_ids": [777888999]}
                return httpx.Response(200, json={"ok": True, "result": True})

            mock.post(f"https://api.telegram.org/bot{config.TELEGRAM_MANAGER_BOT_TOKEN}/setManagedBotAccessSettings").mock(side_effect=_sync_acc)
            r_all = await client.put(
                "/api/agents/siti/telegram/allowed",
                json={"user_ids": ["777888999"]},
                headers=owner_h,
            )
        assert r_all.status_code == 200
        assert [x["id"] for x in r_all.json()["allowed"]] == ["555111222", "777888999"]
        assert "TELEGRAM_ALLOWED_USERS=555111222,777888999" in _env(tg_env, "siti")

        # 6. Dead/deleted bot token detected by getMe 401 -> status=error with clear Indonesian message + cleans .env
        with respx.mock(assert_all_called=True) as mock:
            mock.get(f"https://api.telegram.org/bot{child_token}/getMe").respond(401, json={"ok": False, "description": "Unauthorized"})
            r_dead = await client.get("/api/agents/siti/telegram", headers=owner_h)
        assert r_dead.status_code == 200
        assert r_dead.json()["status"] == "error"
        assert r_dead.json()["error"] == "Bot tidak bisa dipakai lagi. Hubungkan ulang."
        assert "TELEGRAM_BOT_TOKEN" not in _env(tg_env, "siti")

        # 7. DELETE disconnects cleanly & keeps API_SERVER_KEY intact
        r_del = await client.delete("/api/agents/siti/telegram", headers=owner_h)
        assert r_del.status_code == 204
        assert "API_SERVER_KEY=keep-srv-secret" in _env(tg_env, "siti")
        r_gone = await client.get("/api/agents/siti/telegram", headers=owner_h)
        assert r_gone.json()["status"] == "none"


@pytest.mark.anyio
async def test_manual_token_fallback_collision_and_isolation(tg_env):
    owner_h = tg_env["hdr"]("user_a")
    staff_h = tg_env["hdr"]("staff_a")
    other_h = tg_env["hdr"]("user_b")
    manual_tok = "722334455:AAGManualFallbackBotSecretValue123456"

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Bad token format or Telegram 401 -> 422
        r_bad_fmt = await client.post("/api/agents/bram/telegram/token", json={"token": "not-a-token"}, headers=owner_h)
        assert r_bad_fmt.status_code == 422

        with respx.mock(assert_all_called=True) as mock:
            mock.get(f"https://api.telegram.org/bot{manual_tok}/getMe").respond(401, json={"ok": False})
            r_401 = await client.post("/api/agents/bram/telegram/token", json={"token": manual_tok}, headers=owner_h)
        assert r_401.status_code == 422
        assert "TELEGRAM_BOT_TOKEN" not in _env(tg_env, "bram")

        # Valid manual token connects Bram
        with respx.mock(assert_all_called=True) as mock:
            mock.get(f"https://api.telegram.org/bot{manual_tok}/getMe").respond(
                200, json={"ok": True, "result": {"id": 722334455, "username": "BramColorboxBot"}}
            )
            r_ok = await client.post("/api/agents/bram/telegram/token", json={"token": manual_tok}, headers=owner_h)
        assert r_ok.status_code == 200
        assert r_ok.json()["status"] == "connected" and r_ok.json()["username"] == "BramColorboxBot"
        assert f"TELEGRAM_BOT_TOKEN={manual_tok}" in _env(tg_env, "bram")

        # Same bot token cannot be connected to a second employee simultaneously (409)
        with respx.mock(assert_all_called=True) as mock:
            mock.get(f"https://api.telegram.org/bot{manual_tok}/getMe").respond(
                200, json={"ok": True, "result": {"id": 722334455, "username": "BramColorboxBot"}}
            )
            r_dup = await client.post("/api/agents/siti/telegram/token", json={"token": manual_tok}, headers=owner_h)
        assert r_dup.status_code == 409

        # Cross-tenant gets 404
        for method, path, body in [
            ("GET", "/api/agents/bram/telegram", None),
            ("POST", "/api/agents/bram/telegram/start", None),
            ("POST", "/api/agents/bram/telegram/token", {"token": manual_tok}),
            ("PUT", "/api/agents/bram/telegram/allowed", {"user_ids": ["123456"]}),
            ("DELETE", "/api/agents/bram/telegram", None),
        ]:
            resp = await client.request(method, path, json=body, headers=other_h)
            assert resp.status_code == 404

        # Non-admin staff can read own bot status (200), but cannot mutate (403)
        r_staff_get = await client.get("/api/agents/staffbot/telegram", headers=staff_h)
        assert r_staff_get.status_code == 200
        for method, path, body in [
            ("POST", "/api/agents/staffbot/telegram/start", None),
            ("POST", "/api/agents/staffbot/telegram/token", {"token": manual_tok}),
            ("DELETE", "/api/agents/staffbot/telegram", None),
        ]:
            resp = await client.request(method, path, json=body, headers=staff_h)
            assert resp.status_code == 403


@pytest.mark.anyio
async def test_telegram_sessions_adopted_into_web_history(tg_env, monkeypatch):
    owner_h = tg_env["hdr"]("user_a")

    async def fake_hermes_call(bot_id: str, method: str, path: str, **_kw):
        assert path.startswith("/api/sessions")
        return httpx.Response(
            200,
            json={
                "data": [
                    {"id": "tg-dm-555111222", "title": "Tanya stok hoodie", "source": "telegram", "last_active": 2000},
                    {"id": "web-1", "title": "Chat Web", "source": "api_server", "last_active": 1500},
                    {"id": "grup-abc-siti", "title": "Internal grup", "source": "api_server", "last_active": 3000},
                ]
            },
        )

    monkeypatch.setattr(hermes, "call", fake_hermes_call)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/api/bots/siti/sessions", headers=owner_h)
        assert r.status_code == 200
        rows = r.json()["data"]
        assert [s["id"] for s in rows] == ["tg-dm-555111222", "web-1"]
        assert rows[0]["source"] == "telegram"
        assert "tg-dm-555111222" in tg_env["state"]["chat_sessions"]
        assert "grup-abc-siti" not in tg_env["state"]["chat_sessions"]

    # Startup adopt_sessions also adopts source=telegram across active bots cleanly
    tg_env["state"]["chat_sessions"].clear()
    await bots.adopt_sessions()
    assert "tg-dm-555111222" in tg_env["state"]["chat_sessions"]
    assert "web-1" in tg_env["state"]["chat_sessions"]


def test_hermes_rescan_and_recycle_use_control_socket_verbs(tmp_path, monkeypatch):
    import sys
    hermes_home = tmp_path / "hermes"
    gw_dir = hermes_home / "hermes-agent" / "gateway"
    gw_dir.mkdir(parents=True)
    (gw_dir / "__init__.py").write_text("", encoding="utf-8")
    (gw_dir / "control_socket.py").write_text(
        "calls = []\n"
        "def rescan_gateway_profiles(home, *, timeout=8.0):\n"
        "    calls.append(('rescan', str(home), timeout))\n"
        "    return {'served_profiles': ['siti']}\n"
        "def request_unserve_profile(home, name):\n"
        "    calls.append(('unserve', str(home), name))\n"
        "    return {'unserved': name}\n"
        "def request_serve_profile_hot(home, name):\n"
        "    calls.append(('serve', str(home), name))\n"
        "    return {'served': name}\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "HERMES_HOME", hermes_home)
    for mod in list(sys.modules):
        if mod == "gateway" or mod.startswith("gateway."):
            monkeypatch.delitem(sys.modules, mod, raising=False)
    monkeypatch.delitem(sys.modules, "gateway", raising=False)

    r1 = bot_channels._trigger_hermes_rescan_sync()
    r2 = bot_channels._recycle_hermes_profile_sync("siti")
    import gateway.control_socket as cs
    assert r1 == {"served_profiles": ["siti"]}
    assert r2 == {"served": "siti"}
    assert cs.calls == [
        ("rescan", str(hermes_home), 5.0),
        ("unserve", str(hermes_home), "siti"),
        ("serve", str(hermes_home), "siti"),
    ]


@pytest.mark.anyio
async def test_managed_bot_custom_username_fallback_hijack_guard_and_start_hook(tg_env):
    import importlib.util
    owner_h = tg_env["hdr"]("user_a")
    siti_tok = "8812716412:AAGCustomSitiTestBotSecretValue12345"
    bram_tok = "8899001122:AAGCustomBramTestBotSecretValue12345"

    (tg_env["hermes_home"] / "profiles" / "siti" / "SOUL.md").write_text(
        "# Siti \u2014 Frontline Support Specialist\n", encoding="utf-8"
    )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_start = await client.post("/api/agents/siti/telegram/start", headers=owner_h)
        assert r_start.status_code == 200

        # Unrelated stranger bot must NOT hijack user_a's pending pairing
        r_stranger = await client.post(
            "/api/telegram/manager-webhook",
            json={
                "update_id": 9001,
                "managed_bot": {
                    "user": {"id": 999888777, "first_name": "Stranger"},
                    "bot": {"id": 7000001, "username": "evil_other_bot", "first_name": "EvilBot"},
                },
            },
            headers={"X-Telegram-Bot-Api-Secret-Token": "mgr-secret-xyz"},
        )
        assert r_stranger.status_code == 200 and r_stranger.json()["status"] == "pairing_not_found"

        # Operator edited username on Telegram Web to @siti_test_bot -> matches Siti cleanly, even if sendMessage is 403
        with respx.mock(assert_all_called=True) as mock:
            mock.post(f"https://api.telegram.org/bot{config.TELEGRAM_MANAGER_BOT_TOKEN}/getManagedBotToken").respond(
                200, json={"ok": True, "result": siti_tok}
            )
            mock.post(f"https://api.telegram.org/bot{config.TELEGRAM_MANAGER_BOT_TOKEN}/setManagedBotAccessSettings").respond(
                200, json={"ok": True, "result": True}
            )
            mock.post(f"https://api.telegram.org/bot{siti_tok}/sendMessage").respond(
                403, json={"ok": False, "description": "Forbidden: bot can't initiate conversation with a user"}
            )
            r_custom = await client.post(
                "/api/telegram/manager-webhook",
                json={
                    "update_id": 9002,
                    "managed_bot": {
                        "user": {"id": 555111222, "first_name": "Faiz"},
                        "bot": {"id": 8812716412, "username": "siti_test_bot", "first_name": "Siti"},
                    },
                },
                headers={"X-Telegram-Bot-Api-Secret-Token": "mgr-secret-xyz"},
            )
        assert r_custom.status_code == 200 and r_custom.json()["username"] == "siti_test_bot"

        # Returning verified creator can customize BOTH name & username on Bram
        r_bram = await client.post("/api/agents/bram/telegram/start", headers=owner_h)
        assert r_bram.status_code == 200
        with respx.mock(assert_all_called=True) as mock:
            mock.post(f"https://api.telegram.org/bot{config.TELEGRAM_MANAGER_BOT_TOKEN}/getManagedBotToken").respond(
                200, json={"ok": True, "result": bram_tok}
            )
            mock.post(f"https://api.telegram.org/bot{config.TELEGRAM_MANAGER_BOT_TOKEN}/setManagedBotAccessSettings").respond(
                200, json={"ok": True, "result": True}
            )
            mock.post(f"https://api.telegram.org/bot{bram_tok}/sendMessage").respond(200, json={"ok": True, "result": {"message_id": 2}})
            r_bram_wh = await client.post(
                "/api/telegram/manager-webhook",
                json={
                    "update_id": 9003,
                    "managed_bot": {
                        "user": {"id": 555111222, "first_name": "Faiz"},
                        "bot": {"id": 8899001122, "username": "warna_promo_bot", "first_name": "Marketing Colorbox"},
                    },
                },
                headers={"X-Telegram-Bot-Api-Secret-Token": "mgr-secret-xyz"},
            )
        assert r_bram_wh.status_code == 200 and r_bram_wh.json()["bot_id"] == "bram"

    # Verify generated telegram-start hook replies cleanly on Telegram and skips non-Telegram platforms
    handler_path = tg_env["hermes_home"] / "profiles" / "siti" / "hooks" / "telegram-start" / "handler.py"
    spec = importlib.util.spec_from_file_location("test_tg_start_hook", handler_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.handle("command:start", {"platform": "api_server"}) is None
    res = mod.handle("command:start", {"platform": "telegram"})
    assert res["decision"] == "handled" and "Siti" in res["message"]


def test_bot_view_channels_only_for_package_bots():
    """Builtin/legacy bots keep `channels: null` so the frontend's customer_support fallback still shows WhatsApp."""
    base = {"id": "siti", "name": "Siti", "role": "CS", "team": "customer_support", "color": "teal",
            "builtin": True, "template_code": None, "package_meta": {}}
    assert bots.view(base)["channels"] is None

    package = {**base, "id": "sari", "builtin": False, "template_code": "CS-01",
               "package_meta": {"channels": ["whatsapp", "telegram"]}}
    assert bots.view(package)["channels"] == {"whatsapp": True}
