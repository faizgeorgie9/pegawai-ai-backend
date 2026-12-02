"""Tests for R2: Per-user Instagram Business/Creator OAuth, 2-step publish approval, and Canva per-user MCP."""
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
import respx
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient

from bff import actions, artifacts, auth, config, connections, db, integrations, social
from bff.main import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def r2_env(tmp_path, monkeypatch):
    art_dir = tmp_path / "artifacts"
    art_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(config, "BFF_ARTIFACT_DIR", art_dir)
    monkeypatch.setattr(config, "PUBLIC_BASE_URL", "https://app.example.test")
    monkeypatch.setattr(config, "CONNECTIONS_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(config, "INSTAGRAM_APP_ID", "ig-app-123")
    monkeypatch.setattr(config, "INSTAGRAM_APP_SECRET", "ig-sec-456")
    monkeypatch.setattr(config, "CANVA_CLIENT_ID", "canva-cid-123")
    monkeypatch.setattr(config, "CANVA_CLIENT_SECRET", "canva-sec-456")
    monkeypatch.setattr(integrations, "_cache", {})

    state = {
        "oauth_states": {},
        "connections": {},  # (user_id, provider) -> row
        "artifacts": {},    # id -> row
        "social_posts": {},
        "actions": [],
    }

    async def fake_load_user(payload):
        uid = payload.get("sub")
        return {"id": uid, "email": f"{uid}@test.local", "role": "owner", "name": uid, "is_active": True, "token_version": 0}

    monkeypatch.setattr(auth, "load_user_for_token", fake_load_user)

    async def fake_q1(sql, *params):
        s = " ".join(sql.lower().split())
        if "delete from oauth_states where state_hash = %s returning *" in s:
            return state["oauth_states"].pop(params[0], None)
        if "select * from connections where user_id = %s and provider = %s" in s:
            return dict(state["connections"][(params[0], params[1])]) if (params[0], params[1]) in state["connections"] else None
        if "select meta from connections where user_id = %s and provider = %s" in s:
            r = state["connections"].get((params[0], params[1]))
            return {"meta": r["meta"]} if r else None
        if "select scopes from connections where user_id = %s and provider = %s" in s:
            r = state["connections"].get((params[0], params[1]))
            return {"scopes": r["scopes"]} if r else None
        if "delete from connections where user_id = %s and provider = %s returning *" in s:
            return state["connections"].pop((params[0], params[1]), None)
        if "from artifacts where id = %s and user_id = %s" in s:
            r = state["artifacts"].get(params[0])
            return dict(r) if r and r["user_id"] == params[1] else None
        if "update artifacts set public_token = %s" in s:
            tok, _ttl, aid, uid = params
            r = state["artifacts"].get(aid)
            if not r or r["user_id"] != uid:
                return None
            r["public_token"] = tok
            r["public_expires_at"] = datetime.now(timezone.utc) + timedelta(hours=24)
            return {"id": aid, "public_token": tok, "public_expires_at": r["public_expires_at"]}
        if "insert into artifacts" in s:
            aid, uid, bid, rid, sid, name, mime, bsz, sha, w, h, dms, spath = params
            row = {
                "id": aid, "user_id": uid, "bot_id": bid, "run_id": rid, "session_id": sid,
                "name": name, "mime": mime, "bytes": bsz, "sha256": sha,
                "width": w, "height": h, "duration_ms": dms, "storage_path": spath,
                "created_at": datetime.now(timezone.utc),
            }
            state["artifacts"][aid] = row
            return dict(row)
        if "insert into social_posts" in s:
            pid, uid, bid, kind, cap, atts_json = params
            row = {
                "id": pid, "user_id": uid, "bot_id": bid, "platform": "instagram",
                "kind": kind, "caption": cap, "attachment_ids": json.loads(atts_json),
                "status": "draft", "remote_id": None, "permalink": None, "error": None,
                "created_at": datetime.now(timezone.utc), "published_at": None,
            }
            state["social_posts"][pid] = row
            return dict(row)
        if "select * from social_posts where id = %s and user_id = %s" in s:
            r = state["social_posts"].get(params[0])
            return dict(r) if r and r["user_id"] == params[1] else None
        return None

    async def fake_q(sql, *params):
        s = " ".join(sql.lower().split())
        if "select * from connections where user_id = %s" in s:
            return [dict(r) for (uid, _), r in state["connections"].items() if uid == params[0]]
        if "from social_posts where user_id = %s and platform = %s" in s:
            uid, plat, _cap = params
            rows = [dict(r) for r in state["social_posts"].values() if r["user_id"] == uid and r["platform"] == plat]
            rows.sort(key=lambda x: x["created_at"], reverse=True)
            return rows
        return []

    async def fake_ex(sql, *params):
        s = " ".join(sql.lower().split())
        if "insert into oauth_states" in s:
            sh, uid, prov, ver, exp = params
            state["oauth_states"][sh] = {"state_hash": sh, "user_id": uid, "provider": prov, "verifier": ver, "expires_at": exp}
        elif "insert into connections" in s:
            uid, prov, aenc, renc, exp, scopes, acct, meta_json = params
            state["connections"][(uid, prov)] = {
                "user_id": uid, "provider": prov, "access_enc": aenc, "refresh_enc": renc,
                "expires_at": exp, "scopes": list(scopes), "account": acct,
                "meta": json.loads(meta_json), "status": "connected",
                "created_at": datetime.now(timezone.utc), "updated_at": datetime.now(timezone.utc),
            }
        elif "update connections set access_enc = %s, expires_at = %s" in s:
            aenc, exp, uid, prov = params[0], params[1], params[-2], params[-1]
            r = state["connections"].get((uid, prov))
            if r:
                r["access_enc"] = aenc
                r["expires_at"] = exp
        elif "update social_posts set status = 'awaiting_approval'" in s:
            r = state["social_posts"].get(params[0])
            if r and r["user_id"] == params[1]:
                r["status"] = "awaiting_approval"
        elif "update social_posts set status = 'publishing'" in s:
            r = state["social_posts"].get(params[0])
            if r and r["user_id"] == params[1]:
                r["status"] = "publishing"
        elif "update social_posts set status = 'published'" in s:
            mid, perm, pid, uid = params
            r = state["social_posts"].get(pid)
            if r and r["user_id"] == uid:
                r["status"] = "published"
                r["remote_id"] = mid
                r["permalink"] = perm
                r["published_at"] = datetime.now(timezone.utc)
        return None

    async def fake_ask(user_id, kind, summary, payload, source=None):
        rec = {"id": f"act_{len(state['actions'])+1}", "short_id": f"a{len(state['actions'])+1}",
               "user_id": user_id, "kind": kind, "summary": summary, "payload": payload, "status": "pending"}
        state["actions"].append(rec)
        return rec

    monkeypatch.setattr(db, "q1", fake_q1)
    monkeypatch.setattr(db, "q", fake_q)
    monkeypatch.setattr(db, "ex", fake_ex)
    monkeypatch.setattr(actions, "ask", fake_ask)

    return {
        "state": state,
        "art_dir": art_dir,
        "hdr": lambda uid: {"Authorization": f"Bearer {auth.create_token(uid, f'{uid}@test.local')}"},
    }


@pytest.mark.anyio
async def test_instagram_oauth_rejects_personal_and_publishes_via_approval(r2_env):
    hdr_a = r2_env["hdr"]("user_a")
    hdr_b = r2_env["hdr"]("user_b")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Features reports social=True
        rf = await client.get("/api/features", headers=hdr_a)
        assert rf.status_code == 200 and rf.json()["social"] is True

        # 1. Start Instagram OAuth and reject PERSONAL account cleanly
        r_s1 = await client.post("/api/connections/instagram/start", headers=hdr_a)
        assert r_s1.status_code == 200
        st1 = parse_qs(urlsplit(r_s1.json()["url"]).query)["state"][0]
        with respx.mock(assert_all_called=True) as mock:
            mock.post(connections.INSTAGRAM_TOKEN).respond(200, json={"access_token": "short_1", "user_id": "101"})
            mock.get(f"{connections.INSTAGRAM_GRAPH}/access_token").respond(200, json={"access_token": "long_1", "expires_in": 5184000})
            mock.get(f"{connections.INSTAGRAM_GRAPH}/v21.0/me").respond(200, json={"id": "101", "username": "pribadi", "account_type": "PERSONAL"})
            r_cb1 = await client.get(f"/api/connections/instagram/callback?code=c1%23_&state={st1}", follow_redirects=False)
        assert r_cb1.status_code == 303
        assert "reason=personal" in r_cb1.headers["location"]
        assert ("user_a", "instagram") not in r2_env["state"]["connections"]

        # 2. BUSINESS account succeeds & /api/connections returns {username, type}
        r_s2 = await client.post("/api/connections/instagram/start", headers=hdr_a)
        st2 = parse_qs(urlsplit(r_s2.json()["url"]).query)["state"][0]
        with respx.mock(assert_all_called=True) as mock:
            mock.post(connections.INSTAGRAM_TOKEN).respond(200, json={"access_token": "short_2", "user_id": "202"})
            mock.get(f"{connections.INSTAGRAM_GRAPH}/access_token").respond(200, json={"access_token": "long_ig_tok", "expires_in": 5184000})
            mock.get(f"{connections.INSTAGRAM_GRAPH}/v21.0/me").respond(200, json={"id": "202", "username": "colorbox.id", "account_type": "BUSINESS"})
            r_cb2 = await client.get(f"/api/connections/instagram/callback?code=c2&state={st2}", follow_redirects=False)
        assert r_cb2.status_code == 303 and "connect=ok&app=instagram" in r_cb2.headers["location"]

        with respx.mock(assert_all_called=True) as mock:
            mock.get(f"{connections.INSTAGRAM_GRAPH}/v21.0/me").respond(200, json={"id": "202", "username": "colorbox.id", "account_type": "BUSINESS"})
            r_list = await client.get("/api/connections?fresh=1", headers=hdr_a)
        ig_item = [x for x in r_list.json() if x["provider"] == "instagram"][0]
        assert ig_item["status"] == "connected"
        assert ig_item["account"] == {"username": "colorbox.id", "type": "BUSINESS"}

        # 3. Create owned artifact, draft post, request approval, then publish on approval
        png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
        att = await artifacts.save_bytes(user_id="user_a", bot_id="bram", filename="promo.png", data=png_bytes)
        assert att is not None

        # User B cannot draft with User A's artifact
        with pytest.raises(auth.ApiError):
            await social.draft_post("user_b", "bram", caption="Steal", attachment_ids=[att["id"]], kind="image")

        draft = await social.draft_post("user_a", "bram", caption="Promo Colorbox!", attachment_ids=[att["id"]], kind="image")
        act = await social.request_publish_post("user_a", "bram", draft["id"])
        assert act["kind"] == "social_publish_post"
        assert r2_env["state"]["social_posts"][draft["id"]]["status"] == "awaiting_approval"

        with respx.mock(assert_all_called=True) as mock:
            mock.post(f"{social.IG_GRAPH}/202/media").respond(200, json={"id": "cont_1"})
            mock.post(f"{social.IG_GRAPH}/202/media_publish").respond(200, json={"id": "media_99"})
            mock.get(f"{social.IG_GRAPH}/media_99").respond(200, json={"permalink": "https://instagram.com/p/abc"})
            msg = await social.publish_post_now("user_a", act["payload"])
        assert "https://instagram.com/p/abc" in msg

        r_posts = await client.get("/api/social/posts?platform=instagram", headers=hdr_a)
        assert r_posts.status_code == 200 and r_posts.json()[0]["status"] == "published"
        r_posts_b = await client.get("/api/social/posts?platform=instagram", headers=hdr_b)
        assert r_posts_b.json() == []


@pytest.mark.anyio
async def test_canva_oauth_per_user_isolation_and_artifact_export(r2_env, monkeypatch):
    hdr_a = r2_env["hdr"]("user_a")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_start = await client.post("/api/connections/canva/start", headers=hdr_a)
        assert r_start.status_code == 200 and "canva.com/api/oauth/authorize" in r_start.json()["url"]
        st = parse_qs(urlsplit(r_start.json()["url"]).query)["state"][0]
        with respx.mock(assert_all_called=True) as mock:
            mock.post(connections.CANVA_TOKEN).respond(200, json={"access_token": "canva_tok_a", "refresh_token": "canva_ref_a", "expires_in": 3600})
            mock.get(connections.CANVA_PROFILE).respond(200, json={"profile": {"display_name": "Desain Colorbox"}})
            r_cb = await client.get(f"/api/connections/canva/callback?code=cv1&state={st}", follow_redirects=False)
        assert r_cb.status_code == 303 and "connect=ok&app=canva" in r_cb.headers["location"]

    # User B has no Canva connection (isolated per user)
    with pytest.raises(auth.ApiError) as exc_b:
        await social.canva_call_tool("user_b", "bram", "export_design", {})
    assert exc_b.value.extra.get("needs") == "connect"

    # Mock Canva MCP session returning an ephemeral 24h PNG export URL -> saved permanently as R1 artifact
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"

    class _FakeText:
        def __init__(self, text): self.text = text

    class _FakeRes:
        content = [_FakeText("Export siap: https://export-download.canva.com/abc/poster.png?X-Amz-Expires=86400")]

    class _FakeSession:
        def __init__(self, *_a): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *_a): return False
        async def initialize(self): pass
        async def call_tool(self, name, args): return _FakeRes()

    class _FakeClientCtx:
        def __init__(self, url, headers=None):
            assert headers == {"Authorization": "Bearer canva_tok_a"}
        async def __aenter__(self): return (None, None, None)
        async def __aexit__(self, *_a): return False

    monkeypatch.setattr(social, "streamablehttp_client", _FakeClientCtx)
    monkeypatch.setattr(social, "ClientSession", _FakeSession)

    with respx.mock(assert_all_called=True) as mock:
        mock.get("https://export-download.canva.com/abc/poster.png?X-Amz-Expires=86400").respond(200, content=png_bytes)
        res = await social.canva_call_tool("user_a", "bram", "export_design", {"id": "d1"})
    assert len(res["artifacts"]) == 1
    assert res["artifacts"][0]["mime"] == "image/png"


@pytest.mark.anyio
async def test_instagram_unified_login_oauth_and_publish(r2_env, monkeypatch):
    monkeypatch.setattr(config, "INSTAGRAM_LOGIN_CONFIG_ID", "cfg_123456")
    hdr_a = r2_env["hdr"]("user_a")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_start = await client.post("/api/connections/instagram/start", headers=hdr_a)
        assert r_start.status_code == 200
        start_url = r_start.json()["url"]
        assert "facebook.com/v21.0/dialog/oauth" in start_url
        qs = parse_qs(urlsplit(start_url).query)
        assert qs["config_id"] == ["cfg_123456"]
        st = qs["state"][0]

        with respx.mock(assert_all_called=True) as mock:
            mock.get(f"{connections.FB_GRAPH}/oauth/access_token").respond(200, json={"access_token": "fb_short"})
            mock.get(f"{connections.FB_GRAPH}/debug_token").respond(
                200,
                json={"data": {"granular_scopes": [{"scope": "instagram_basic", "target_ids": ["ig_777"]}]}},
            )
            mock.get(f"{connections.FB_GRAPH}/ig_777").respond(200, json={"id": "ig_777", "username": "colorbox_biz"})
            r_cb = await client.get(f"/api/connections/instagram/callback?code=fb_code_1&state={st}", follow_redirects=False)
        assert r_cb.status_code == 303 and "connect=ok&app=instagram" in r_cb.headers["location"]
        assert r2_env["state"]["connections"][("user_a", "instagram")]["account"] == "@colorbox_biz"

        png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
        art = await artifacts.save_bytes(user_id="user_a", bot_id="bram", filename="img.png", data=png_bytes, run_id="run_u1")
        draft = await social.draft_post(
            "user_a", "bram", kind="image", caption="Unified Login Post",
            attachment_ids=[art["id"]],
        )
        with respx.mock(assert_all_called=True) as mock:
            mock.post(f"{social.FB_GRAPH}/ig_777/media").respond(200, json={"id": "cont_u1"})
            mock.post(f"{social.FB_GRAPH}/ig_777/media_publish").respond(200, json={"id": "media_u99"})
            mock.get(f"{social.FB_GRAPH}/media_u99").respond(200, json={"permalink": "https://instagram.com/p/unified"})
            msg = await social.publish_post_now("user_a", {"draft_id": draft["id"]})
        assert "https://instagram.com/p/unified" in msg


@pytest.mark.anyio
async def test_instagram_facebook_scope_mode(r2_env, monkeypatch):
    monkeypatch.setattr(config, "INSTAGRAM_LOGIN_MODE", "facebook")
    monkeypatch.setattr(config, "INSTAGRAM_LOGIN_CONFIG_ID", "")
    hdr_a = r2_env["hdr"]("user_a")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_start = await client.post("/api/connections/instagram/start", headers=hdr_a)
        assert r_start.status_code == 200
        start_url = r_start.json()["url"]
        qs = parse_qs(urlsplit(start_url).query)
        assert "pages_show_list" in qs["scope"][0]
        assert "config_id" not in qs
        st = qs["state"][0]

        with respx.mock(assert_all_called=True) as mock:
            mock.get(f"{connections.FB_GRAPH}/oauth/access_token").respond(200, json={"access_token": "fb_scope_tok"})
            mock.get(f"{connections.FB_GRAPH}/debug_token").respond(200, json={"data": {"granular_scopes": []}})
            mock.get(f"{connections.FB_GRAPH}/me/businesses").respond(200, json={"data": []})
            mock.get(f"{connections.FB_GRAPH}/me/accounts").respond(
                200,
                json={"data": [{"id": "page_9", "name": "Biz Page", "instagram_business_account": {"id": "ig_999", "username": "izz_fbr"}}]},
            )
            r_cb = await client.get(f"/api/connections/instagram/callback?code=fb_c2&state={st}", follow_redirects=False)
        assert r_cb.status_code == 303 and "connect=ok&app=instagram" in r_cb.headers["location"]
        assert r2_env["state"]["connections"][("user_a", "instagram")]["account"] == "@izz_fbr"
