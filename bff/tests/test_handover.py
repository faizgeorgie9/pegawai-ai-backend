"""Tests for K3 Pelanggan / Human Handover: queue, messages, takeover, return, and tenant isolation."""
import asyncio
from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient

from bff import auth, config, db, engine, handover, whatsapp
from bff.main import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def hv_env(monkeypatch):
    monkeypatch.setattr(config, "COLORBOX_TENANT", "user_a")  # user_a is the Colorbox example here
    state = {
        "users": {
            "user_a": {"id": "user_a", "email": "a@colorbox.co.id", "role": "owner", "name": "Owner A", "is_active": True, "token_version": 0},
            "user_b": {"id": "user_b", "email": "b@other.co.id", "role": "owner", "name": "Owner B", "is_active": True, "token_version": 0},
        },
        "handovers": {},  # (user_id, sender) -> row
        "messages": [],
    }
    whatsapp._paused_senders.clear()

    async def fake_load_user(payload):
        return dict(state["users"][payload["sub"]])

    monkeypatch.setattr(auth, "load_user_for_token", fake_load_user)

    async def fake_q1(sql, *params):
        s = " ".join(sql.lower().split())
        if "select name from users where id = %s" in s:
            u = state["users"].get(params[0])
            return {"name": u["name"]} if u else None
        if "select id, state from whatsapp_handovers where user_id = %s and sender = %s" in s:
            r = state["handovers"].get((params[0], params[1]))
            return {"id": r["id"], "state": r["state"]} if r else None
        if "select * from whatsapp_handovers where id = %s and user_id = %s" in s:
            for r in state["handovers"].values():
                if r["id"] == params[0] and r["user_id"] == params[1]:
                    return dict(r)
            return None
        return None

    async def fake_q(sql, *params):
        s = " ".join(sql.lower().split())
        if "from whatsapp_messages m left join whatsapp_handovers" in s:
            uid = params[0]
            known = {r["sender"] for r in state["handovers"].values() if r["user_id"] == uid}
            out = []
            for m in state["messages"]:
                if m["user_id"] == uid and m["sender"] not in known:
                    known.add(m["sender"])
                    out.append(dict(m))
            return out
        if "from whatsapp_handovers h" in s:
            uid = params[0]
            rows = []
            for r in state["handovers"].values():
                if r["user_id"] != uid:
                    continue
                msgs = [m for m in state["messages"] if m["user_id"] == uid and m["sender"] == r["sender"]]
                row = dict(r)
                row["message_count"] = len(msgs)
                row["last_message"] = msgs[-1]["message"] if msgs else ""
                row["last_at"] = msgs[-1]["created_at"] if msgs else r["updated_at"]
                rows.append(row)
            rows.sort(key=lambda x: x["last_at"], reverse=True)
            return rows
        if "from whatsapp_messages where user_id = %s and sender = %s" in s:
            uid, snd = params
            return [dict(m) for m in state["messages"] if m["user_id"] == uid and m["sender"] == snd]
        return []

    async def fake_ex(sql, *params):
        s = " ".join(sql.lower().split())
        if "insert into whatsapp_messages" in s:
            if len(params) == 9:
                mid, uid, snd, cname, msg, bid, st, reply, _meta = params
            else:
                mid, uid, snd, cname, msg, _meta = params
                bid, st, reply = "human", "needs_human", ""
            state["messages"].append({
                "id": mid, "user_id": uid, "sender": snd, "customer_name": cname,
                "direction": "inbound", "message": msg, "bot_id": bid, "status": st,
                "response_text": reply, "created_at": datetime.now(timezone.utc),
            })
        elif "insert into whatsapp_handovers" in s and "on conflict (user_id, sender) do update" in s:
            cid, uid, snd, cust, bid, st, rsn, tby, res_at = params
            cur = state["handovers"].get((uid, snd))
            now = datetime.now(timezone.utc)
            state["handovers"][(uid, snd)] = {
                "id": cid, "user_id": uid, "sender": snd,
                "customer": cust or (cur["customer"] if cur else ""),
                "bot_id": bid, "state": st, "reason": rsn, "taken_by": tby,
                "resume_at": res_at,
                "since": now if (not cur or cur["state"] != st) else cur["since"],
                "updated_at": now,
            }
        elif "update whatsapp_handovers set state = 'human'" in s:
            staff, res_at, cid, uid = params
            for r in state["handovers"].values():
                if r["id"] == cid and r["user_id"] == uid:
                    r["state"] = "human"
                    r["taken_by"] = staff
                    r["resume_at"] = res_at
                    r["since"] = datetime.now(timezone.utc)
                    r["updated_at"] = datetime.now(timezone.utc)
        elif "update whatsapp_handovers set state = 'bot'" in s:
            cid, uid = params
            for r in state["handovers"].values():
                if r["id"] == cid and r["user_id"] == uid:
                    r["state"] = "bot"
                    r["reason"] = ""
                    r["taken_by"] = ""
                    r["resume_at"] = None
                    r["since"] = datetime.now(timezone.utc)
                    r["updated_at"] = datetime.now(timezone.utc)
        return None

    monkeypatch.setattr(db, "q1", fake_q1)
    monkeypatch.setattr(db, "q", fake_q)
    monkeypatch.setattr(db, "ex", fake_ex)
    return {
        "state": state,
        "hdr": lambda uid: {"Authorization": f"Bearer {auth.create_token(uid, state['users'][uid]['email'])}"},
    }


@pytest.mark.anyio
async def test_pelanggan_handover_lifecycle_and_isolation(hv_env):
    hdr_a = hv_env["hdr"]("user_a")
    hdr_b = hv_env["hdr"]("user_b")

    res = await whatsapp.route_and_process_message("user_a", "6281234567890", "Budi", "Halo, saya mau bicara dengan staf manusia")
    assert res["status"] == "needs_human"

    cid = handover.conv_id("user_a", "6281234567890")
    # The SSE frame names the conversation and the customer, so it goes to A's own key, never the shared stream.
    q = engine.hub.subscribe("user:user_a")
    q_shared = engine.hub.subscribe("*")
    q_b = engine.hub.subscribe("user:user_b")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_feat = await client.get("/api/features", headers=hdr_a)
        assert r_feat.status_code == 200 and r_feat.json()["pelanggan"] is True
        assert r_feat.headers["cache-control"] == "private, max-age=300"

        r_list = await client.get("/api/conversations?state=needs_human", headers=hdr_a)
        assert r_list.status_code == 200
        data = r_list.json()
        assert data["counts"]["needs_human"] == 1
        assert data["items"][0]["id"] == cid and data["items"][0]["phone_tail"] == "7890"

        r_msgs = await client.get(f"/api/conversations/{cid}/messages", headers=hdr_a)
        assert r_msgs.status_code == 200
        assert [m["from"] for m in r_msgs.json()["items"]] == ["customer", "bot"]

        # Takeover by Owner A
        r_take = await client.post(f"/api/conversations/{cid}/takeover", headers=hdr_a)
        assert r_take.status_code == 200
        assert r_take.json()["state"] == "human" and r_take.json()["taken_by"] == "Owner A"
        assert whatsapp.is_sender_paused("6281234567890") is True
        kind, payload = q.get_nowait()
        assert kind == "handover" and payload["conversation_id"] == cid and payload["state"] == "human"
        assert payload["customer"] == "Budi" and payload["bot_id"] and payload["at"]
        assert q_b.empty() and q_shared.empty()  # another tenant (and the shared stream) never sees the name

        # Cross-tenant gets 404
        r_other = await client.get(f"/api/conversations/{cid}", headers=hdr_b)
        assert r_other.status_code == 404

        # Return to AI bot
        r_ret = await client.post(f"/api/conversations/{cid}/return", headers=hdr_a)
        assert r_ret.status_code == 200
        assert r_ret.json()["state"] == "bot"
        assert whatsapp.is_sender_paused("6281234567890") is False
        kind, payload = q.get_nowait()
        assert kind == "handover" and payload["conversation_id"] == cid and payload["state"] == "bot"
    for key, queue in (("*", q_shared), ("user:user_a", q), ("user:user_b", q_b)):
        engine.hub.unsubscribe(key, queue)


def test_resume_at_expiry_returns_the_conversation_to_the_bot(monkeypatch):
    now = datetime.now(timezone.utc)
    row = {"id": "wa_x", "user_id": "user_a", "sender": "6281234567890", "customer": "Budi", "bot_id": "siti",
           "state": "bot", "reason": "", "taken_by": "", "resume_at": None, "since": now, "updated_at": now}

    async def q(sql, *_p):
        return [dict(row)] if "update whatsapp_handovers" in " ".join(sql.lower().split()) else []

    monkeypatch.setattr(db, "q", q)
    q_events = engine.hub.subscribe("user:user_a")
    asyncio.run(handover._expire_due("user_a"))
    kind, payload = q_events.get_nowait()
    engine.hub.unsubscribe("user:user_a", q_events)
    assert kind == "handover" and payload["conversation_id"] == "wa_x" and payload["state"] == "bot"
    assert payload["customer"] == "Budi"


@pytest.mark.anyio
async def test_handover_event_never_reaches_another_tenant(hv_env):
    q_a = engine.hub.subscribe("user:user_a")
    q_b = engine.hub.subscribe("user:user_b")
    q_shared = engine.hub.subscribe("*")
    try:
        await whatsapp.route_and_process_message("user_a", "628111222333", "Rina Uji", "Saya mau bicara dengan manusia")
        kind, payload = q_a.get_nowait()
        assert kind == "handover" and payload["customer"] == "Rina Uji"
        assert q_b.empty()
        assert q_shared.empty()
    finally:
        for key, queue in (("user:user_a", q_a), ("user:user_b", q_b), ("*", q_shared)):
            engine.hub.unsubscribe(key, queue)
