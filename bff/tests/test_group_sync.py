"""Tests for External Telegram Group Sync (Web Group <-> External Telegram Group / Forum Topic)."""
from datetime import datetime, timedelta, timezone
import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from bff import auth, connections, db, group_sync, groups, telegram
from bff.main import app

SECRET = telegram.TELEGRAM_WEBHOOK_SECRET
GID = str(uuid.UUID("11111111-1111-1111-1111-111111111111"))


def _mock_user(monkeypatch, uid: str, role: str):
    async def _fake_load(_payload):
        return {
            "id": uid,
            "email": f"{uid}@pegawai.ai",
            "role": role,
            "name": uid,
            "is_active": True,
            "token_version": 0,
            "tenant_user_id": "owner_1",
        }

    monkeypatch.setattr(auth, "load_user_for_token", _fake_load)
    token = auth.create_token(uid, f"{uid}@pegawai.ai", role=role, name=uid)
    return {"Authorization": f"Bearer {token}"}


class _FakeSyncStore:
    """In-memory stand-in for `external_group_pairings`, `external_group_links`, `groups`, `bots`, and `bot_channels`."""

    def __init__(self):
        self.pairings: dict[str, dict] = {}
        self.links: dict[str, dict] = {}
        self.groups: dict[str, dict] = {
            GID: {"id": GID, "user_id": "owner_1", "name": "Tim Marketing", "deleted_at": None, "archived_at": None}
        }
        self.bots: dict[str, dict] = {
            "siti": {"id": "siti", "name": "Siti"},
            "bram": {"id": "bram", "name": "Bram"},
        }
        self.bot_channels: dict[str, dict] = {}

    async def q1(self, sql: str, *args):
        s = " ".join(sql.lower().split())
        if "from external_group_pairings" in s and "where code = %s" in s:
            row = self.pairings.get(args[0])
            if not row:
                return None
            if "expires_at > now()" in s and row["expires_at"] <= datetime.now(timezone.utc):
                return None
            return dict(row)
        if "from groups where id = %s" in s:
            g = self.groups.get(str(args[0]))
            return dict(g) if g else None
        if "delete from external_group_links where id = %s and group_id = %s" in s:
            lid, gid = args[0], str(args[1])
            row = self.links.get(lid)
            if row and row["group_id"] == gid:
                del self.links[lid]
                return {"id": lid}
            return None
        if "delete from external_group_links where channel = 'telegram'" in s:
            chat_id, tid = int(args[0]), int(args[1])
            for lid, row in list(self.links.items()):
                if row["external_chat_id"] == chat_id and (row["thread_id"] or 0) == tid:
                    del self.links[lid]
                    return {"id": lid, "group_id": row["group_id"], "title": row["title"]}
            return None
        if "from external_group_links l join groups g" in s:
            chat_id, tid = int(args[0]), int(args[1])
            for row in self.links.values():
                if row["external_chat_id"] == chat_id and (row["thread_id"] or 0) == tid:
                    g = self.groups.get(row["group_id"])
                    if g and not g["deleted_at"] and not g["archived_at"]:
                        return {**row, "group_name": g["name"]}
            return None
        if "from external_group_links where channel = 'telegram'" in s:
            chat_id, tid = int(args[0]), int(args[1])
            for row in self.links.values():
                if row["external_chat_id"] == chat_id and (row["thread_id"] or 0) == tid:
                    return {"id": row["id"]}
            return None
        if "select name from bots where id = %s" in s:
            b = self.bots.get(args[0])
            return {"name": b["name"]} if b else None
        if "select token_enc from bot_channels" in s:
            ch = self.bot_channels.get(args[0])
            return dict(ch) if ch else None
        return None

    async def q(self, sql: str, *args):
        s = " ".join(sql.lower().split())
        if "from external_group_links" in s and "where group_id = %s" in s:
            gid = str(args[0])
            return [dict(r) for r in self.links.values() if r["group_id"] == gid]
        if "select bot_id, username from bot_channels" in s:
            wanted = set(args[0] or [])
            return [
                {"bot_id": bid, "username": ch["username"]}
                for bid, ch in self.bot_channels.items()
                if bid in wanted and ch.get("username")
            ]
        return []

    async def ex(self, sql: str, *args):
        s = " ".join(sql.lower().split())
        if "delete from external_group_pairings where expires_at <= now()" in s:
            now = datetime.now(timezone.utc)
            self.pairings = {k: v for k, v in self.pairings.items() if v["expires_at"] > now}
            return
        if "insert into external_group_pairings" in s:
            code, gid, uid, exp = args
            self.pairings[code] = {"code": code, "group_id": str(gid), "user_id": uid, "expires_at": exp}
            return
        if "delete from external_group_pairings where code = %s" in s:
            self.pairings.pop(args[0], None)
            return
        if "insert into external_group_links" in s:
            lid, gid, uid, chat_id, tid, title = args
            self.links[lid] = {
                "id": lid,
                "group_id": str(gid),
                "user_id": uid,
                "channel": "telegram",
                "external_chat_id": int(chat_id),
                "thread_id": tid,
                "title": title,
                "created_at": datetime.now(timezone.utc),
            }
            return
        if "update external_group_links set" in s:
            gid, uid, title, tid, lid = args
            self.links[lid].update(group_id=str(gid), user_id=uid, title=title, thread_id=tid)
            return


@pytest.fixture
def sync_env(monkeypatch):
    store = _FakeSyncStore()
    sent: list[dict] = []
    routed: list[dict] = []

    monkeypatch.setattr(db, "q1", store.q1)
    monkeypatch.setattr(db, "q", store.q)
    monkeypatch.setattr(db, "ex", store.ex)

    async def fake_get_group(user_id, gid, viewer_id=None, admin=True):
        return dict(store.groups[gid])

    async def fake_members(gid):
        return [{"bot_id": "siti", "name": "Siti"}, {"bot_id": "bram", "name": "Bram"}]

    async def fake_send(
        user_id,
        gid,
        text,
        mode,
        kb_items=None,
        sender=None,
        *,
        source_channel=None,
        source_chat_id=None,
        source_thread_id=None,
    ):
        routed.append(
            {
                "user_id": user_id,
                "gid": gid,
                "text": text,
                "mode": mode,
                "sender": sender,
                "source_channel": source_channel,
                "source_chat_id": source_chat_id,
                "source_thread_id": source_thread_id,
            }
        )
        return {"message": {"id": len(routed)}, "queued": False}

    async def fake_tg_send(chat_id, text, parse_mode="HTML", mock=False, *, token=None, message_thread_id=None):
        sent.append(
            {
                "chat_id": chat_id,
                "text": text,
                "token": token,
                "message_thread_id": message_thread_id,
            }
        )
        return {"ok": True, "parts_sent": 1, "chunks": []}

    monkeypatch.setattr(groups, "get_group", fake_get_group)
    monkeypatch.setattr(groups, "members", fake_members)
    monkeypatch.setattr(groups, "send", fake_send)
    monkeypatch.setattr(telegram, "send_telegram_message", fake_tg_send)
    telegram._seen_update_ids.clear()
    return store, sent, routed


@pytest.mark.anyio
async def test_pairing_link_inbound_routing_and_unlink_flow(sync_env):
    store, sent, routed = sync_env

    # 1. Admin generates a 6-char pairing code
    pairing = await group_sync.start_telegram_pairing("owner_1", GID)
    code = pairing["code"]
    assert len(code) == 6
    assert pairing["command"] == f"/link {code}"

    # 2. Unlinked group message is quietly ignored
    res_ignored = await telegram.process_telegram_update(
        {
            "update_id": 9001,
            "message": {
                "chat": {"id": -100999888, "type": "supergroup", "title": "Tim Colorbox"},
                "from": {"id": 42, "first_name": "Faiz", "is_bot": False},
                "text": "Halo semua",
            },
        },
        SECRET,
    )
    assert res_ignored["status"] == "unlinked_group_ignored"
    assert not sent and not routed

    # 3. Link Telegram supergroup (with Forum Topic thread_id=55) using /link@botname CODE
    res_link = await telegram.process_telegram_update(
        {
            "update_id": 9002,
            "message": {
                "chat": {"id": -100999888, "type": "supergroup", "title": "Tim Colorbox"},
                "message_thread_id": 55,
                "from": {"id": 42, "first_name": "Faiz", "is_bot": False},
                "text": f"/link@pegawai_ai_bot {code.lower()}",
            },
        },
        SECRET,
    )
    assert res_link["status"] == "group_linked"
    assert res_link["group_id"] == GID
    assert sent[-1]["chat_id"] == -100999888
    assert sent[-1]["message_thread_id"] == 55
    assert "Tim Marketing" in sent[-1]["text"]

    # 4. Pairing code is one-time use: reusing it fails
    res_reuse = await telegram.process_telegram_update(
        {
            "update_id": 9003,
            "message": {
                "chat": {"id": -100999888, "type": "supergroup", "title": "Tim Colorbox"},
                "message_thread_id": 55,
                "from": {"id": 42, "first_name": "Faiz", "is_bot": False},
                "text": f"/link {code}",
            },
        },
        SECRET,
    )
    assert res_reuse["status"] == "group_link_failed"

    # 5. Bot messages inside the group are ignored (prevents bot-to-bot loops)
    res_bot = await telegram.process_telegram_update(
        {
            "update_id": 9004,
            "message": {
                "chat": {"id": -100999888, "type": "supergroup", "title": "Tim Colorbox"},
                "message_thread_id": 55,
                "from": {"id": 777, "first_name": "SitiBot", "is_bot": True},
                "text": "Balasan bot",
            },
        },
        SECRET,
    )
    assert res_bot["status"] == "bot_message_ignored"
    assert not routed

    # 6. Edited messages in groups are ignored
    res_edit = await telegram.process_telegram_update(
        {
            "update_id": 9005,
            "edited_message": {
                "chat": {"id": -100999888, "type": "supergroup", "title": "Tim Colorbox"},
                "message_thread_id": 55,
                "from": {"id": 42, "first_name": "Faiz", "is_bot": False},
                "text": "Pesan diedit",
            },
        },
        SECRET,
    )
    assert res_edit["status"] == "group_edit_ignored"
    assert not routed

    # 7. Normal human message routes into Web Group with anti-loop source metadata
    res_msg = await telegram.process_telegram_update(
        {
            "update_id": 9006,
            "message": {
                "chat": {"id": -100999888, "type": "supergroup", "title": "Tim Colorbox"},
                "message_thread_id": 55,
                "from": {"id": 42, "first_name": "Faiz", "last_name": "F", "is_bot": False},
                "text": "@Siti tolong cek stok hoodie ya",
            },
        },
        SECRET,
    )
    assert res_msg["status"] == "group_message_routed"
    assert len(routed) == 1
    assert routed[0]["gid"] == GID
    assert routed[0]["sender"] == {"id": "tg:42", "name": "Faiz F"}
    assert routed[0]["source_channel"] == "telegram"
    assert routed[0]["source_chat_id"] == -100999888
    assert routed[0]["source_thread_id"] == 55

    # 8. /groupstatus reports active link
    res_status = await telegram.process_telegram_update(
        {
            "update_id": 9007,
            "message": {
                "chat": {"id": -100999888, "type": "supergroup", "title": "Tim Colorbox"},
                "message_thread_id": 55,
                "from": {"id": 42, "first_name": "Faiz", "is_bot": False},
                "text": "/groupstatus",
            },
        },
        SECRET,
    )
    assert res_status["linked"] is True

    # 9. /unlink disconnects the group
    res_unlink = await telegram.process_telegram_update(
        {
            "update_id": 9008,
            "message": {
                "chat": {"id": -100999888, "type": "supergroup", "title": "Tim Colorbox"},
                "message_thread_id": 55,
                "from": {"id": 42, "first_name": "Faiz", "is_bot": False},
                "text": "/unlink",
            },
        },
        SECRET,
    )
    assert res_unlink["status"] == "group_unlinked"
    assert not store.links


@pytest.mark.anyio
async def test_outbound_mirror_uses_bot_token_or_fallback_and_suppresses_echo(sync_env, monkeypatch):
    store, sent, _ = sync_env
    store.links["egl_1"] = {
        "id": "egl_1",
        "group_id": GID,
        "user_id": "owner_1",
        "channel": "telegram",
        "external_chat_id": -100111222,
        "thread_id": 12,
        "title": "Grup A",
        "created_at": datetime.now(timezone.utc),
    }
    store.links["egl_2"] = {
        "id": "egl_2",
        "group_id": GID,
        "user_id": "owner_1",
        "channel": "telegram",
        "external_chat_id": -100333444,
        "thread_id": None,
        "title": "Grup B",
        "created_at": datetime.now(timezone.utc),
    }

    # Siti has her own per-bot Telegram token; Bram falls back to default token
    store.bot_channels["siti"] = {"token_enc": "enc_siti"}
    monkeypatch.setattr(connections, "decrypt", lambda v: "123456:SITI_OWN_TOKEN" if v == "enc_siti" else "")

    # Bot reply from Siti -> uses her own token, no redundant bold prefix
    n1 = await group_sync.mirror_to_external(GID, "bot", "Stok hoodie masih aman!", bot_id="siti")
    assert n1 == 2
    assert sent[0]["chat_id"] == -100111222
    assert sent[0]["message_thread_id"] == 12
    assert sent[0]["token"] == "123456:SITI_OWN_TOKEN"
    assert sent[0]["text"] == "Stok hoodie masih aman!"

    # Bot reply from Bram -> falls back to default token with bold name header
    sent.clear()
    n2 = await group_sync.mirror_to_external(GID, "bot", "Siap buat caption promo!", bot_id="bram")
    assert n2 == 2
    assert sent[0]["token"] is None
    assert sent[0]["text"] == "**Bram**\nSiap buat caption promo!"

    # Web human message -> mirrors to both linked Telegram groups with sender header
    sent.clear()
    n3 = await group_sync.mirror_to_external(GID, "user", "Halo dari web", sender={"id": "u1", "name": "Ivana"})
    assert n3 == 2
    assert sent[0]["text"] == "**[Ivana]**\nHalo dari web"

    # Anti-loop: message originating from Grup A (chat -100111222, thread 12) is NOT echoed back to Grup A,
    # but IS forwarded to Grup B (-100333444).
    sent.clear()
    n4 = await group_sync.mirror_to_external(
        GID,
        "user",
        "Halo dari Grup A",
        sender={"id": "tg:42", "name": "Faiz"},
        source_channel="telegram",
        source_chat_id=-100111222,
        source_thread_id=12,
    )
    assert n4 == 1
    assert len(sent) == 1
    assert sent[0]["chat_id"] == -100333444


@pytest.mark.anyio
async def test_group_links_endpoints_enforce_rbac(sync_env, monkeypatch):
    store, _, _ = sync_env
    store.links["egl_1"] = {
        "id": "egl_1",
        "group_id": GID,
        "user_id": "owner_1",
        "channel": "telegram",
        "external_chat_id": -100555666,
        "thread_id": None,
        "title": "Grup Uji",
        "created_at": datetime.now(timezone.utc),
    }

    hdr_member = _mock_user(monkeypatch, "emp_1", "member")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_list = await client.get(f"/api/groups/{GID}/links", headers=hdr_member)
        assert r_list.status_code == 200
        assert len(r_list.json()) == 1

        # Non-admin cannot start pairing or unlink
        assert (await client.post(f"/api/groups/{GID}/links/telegram/start", headers=hdr_member)).status_code == 403
        assert (await client.delete(f"/api/groups/{GID}/links/egl_1", headers=hdr_member)).status_code == 403

    hdr_owner = _mock_user(monkeypatch, "owner_1", "owner")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_start = await client.post(f"/api/groups/{GID}/links/telegram/start", headers=hdr_owner)
        assert r_start.status_code == 201
        assert len(r_start.json()["code"]) == 6

        r_del = await client.delete(f"/api/groups/{GID}/links/egl_1", headers=hdr_owner)
        assert r_del.status_code == 204
        assert not store.links


@pytest.mark.anyio
async def test_per_bot_send_failure_falls_back_to_coordinator_and_strips_plan_json(sync_env, monkeypatch):
    store, sent, routed = sync_env
    store.links["egl_1"] = {
        "id": "egl_1",
        "group_id": GID,
        "user_id": "owner_1",
        "channel": "telegram",
        "external_chat_id": -100777888,
        "thread_id": None,
        "title": "Grup Fallback",
        "created_at": datetime.now(timezone.utc),
    }
    store.bot_channels["siti"] = {"token_enc": "enc_siti", "username": "siti_try_bot"}
    monkeypatch.setattr(connections, "decrypt", lambda v: "123456:SITI_OWN_TOKEN" if v == "enc_siti" else "")

    async def fake_tg_send_with_403(chat_id, text, parse_mode="HTML", mock=False, *, token=None, message_thread_id=None):
        sent.append({"chat_id": chat_id, "text": text, "token": token, "message_thread_id": message_thread_id})
        if token is not None:
            return {"ok": True, "parts_sent": 1, "chunks": [{"ok": False, "error_code": 403, "description": "Forbidden"}]}
        return {"ok": True, "parts_sent": 1, "chunks": [{"ok": True}]}

    monkeypatch.setattr(telegram, "send_telegram_message", fake_tg_send_with_403)

    # 1. Per-bot token gets 403 (bot not in Telegram group) -> automatically falls back to coordinator bot with **Siti**
    plan_msg = (
        "Ini draf rencana minggu ini.\n\n"
        '```json\n{"plan":{"title":"Promo Hoodie","days":[{"date":"2026-12-12","theme":"Story","products":["Hoodie"],"brief":"3 gaya","time":"09:00"}]}}\n```'
    )
    n = await group_sync.mirror_to_external(GID, "bot", plan_msg, bot_id="siti")
    assert n == 1
    assert len(sent) == 2
    assert sent[0]["token"] == "123456:SITI_OWN_TOKEN"
    assert sent[1]["token"] is None
    assert sent[1]["text"].startswith("**Siti**\nIni draf rencana minggu ini.")
    assert "```json" not in sent[1]["text"]
    assert "Promo Hoodie" in sent[1]["text"]

    # 2. Inbound @siti_try_bot mention is rewritten to @Siti so groups._mentioned matches
    res = await telegram.process_telegram_update(
        {
            "update_id": 9101,
            "message": {
                "chat": {"id": -100777888, "type": "supergroup", "title": "Grup Fallback"},
                "from": {"id": 99, "first_name": "Faiz", "is_bot": False},
                "text": "@siti_try_bot cek pesanan terbaru",
            },
        },
        SECRET,
    )
    assert res["status"] == "group_message_routed"
    assert routed[-1]["text"] == "@Siti cek pesanan terbaru"


def test_bot_channels_locks_per_agent_hermes_bots_to_dms_only(tmp_path, monkeypatch):
    from bff import bot_channels, harden, hermes

    prof = tmp_path / "bimo"
    prof.mkdir()
    monkeypatch.setattr(hermes, "profile_dir", lambda slug: prof)
    monkeypatch.setattr(harden, "harden_telegram", lambda slug: None)

    bot_channels._sync_profile_telegram_env("bimo", "123456:TOKEN", [42])
    env_text = (prof / ".env").read_text(encoding="utf-8")
    assert "TELEGRAM_ALLOWED_CHATS=0" in env_text
    assert "TELEGRAM_GUEST_MODE=false" in env_text

    bot_channels._sync_profile_telegram_env("bimo", None, [])
    env_cleared = (prof / ".env").read_text(encoding="utf-8")
    assert "TELEGRAM_ALLOWED_CHATS" not in env_cleared
    assert "TELEGRAM_GUEST_MODE" not in env_cleared

