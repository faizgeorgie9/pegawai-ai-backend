"""Connections (Google Drive, Gmail): OAuth state and PKCE, encrypted token storage, refresh and revoked grants,
Drive import, Gmail draft shape, user scoping. Provider endpoints are mocked with respx; nothing leaves the machine.
The tests marked with_db need TEST_DATABASE_URL (see test_scheduler.py)."""
import asyncio
import base64
import email
import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
import respx
from cryptography.fernet import Fernet
from test_kb import xlsx_bytes
from test_scheduler import with_db

from bff import config, connections, integrations, kb
from bff.errors import ApiError


@pytest.fixture(autouse=True)
def creds(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "gid")
    monkeypatch.setattr(config, "GOOGLE_CLIENT_SECRET", "gsecret")
    monkeypatch.setattr(config, "CONNECTIONS_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(config, "PUBLIC_BASE_URL", "http://localhost:5173")
    monkeypatch.setattr(config, "TIKTOK_CLIENT_KEY", "")
    monkeypatch.setattr(config, "TIKTOK_CLIENT_SECRET", "")


def uid():
    return f"u-{uuid.uuid4().hex[:8]}"


def qs(url):
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


async def consent(user, provider):
    """Start a consent and return (state, query of the callback redirect target is checked by callers)."""
    return qs((await connections.start(user, provider))["url"])["state"]


def google_ok(scope, refresh="rt-1", expires_in=3600):
    return {"access_token": "at-1", "refresh_token": refresh, "expires_in": expires_in, "scope": scope}


DRIVE_SCOPE = "openid https://www.googleapis.com/auth/userinfo.email https://www.googleapis.com/auth/drive"
GMAIL_SCOPE = "openid https://www.googleapis.com/auth/gmail.compose"


async def connect_google(user, provider="gdrive", scope=DRIVE_SCOPE):
    state = await consent(user, provider)
    with respx.mock:
        respx.post(connections.GOOGLE_TOKEN).respond(json=google_ok(scope))
        respx.get(connections.GOOGLE_USERINFO).respond(json={"email": "owner@example.com"})
        return await connections.callback(user, "google", {"code": "c1", "state": state})


# ---------- configuration ----------

def test_missing_env_means_not_configured(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "")
    assert not connections.configured("gdrive") and not connections.configured("gmail")
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "gid")
    assert connections.configured("gdrive")
    monkeypatch.setattr(config, "CONNECTIONS_KEY", "")
    assert not connections.configured("gdrive")  # no key: no tokens are ever stored
    with pytest.raises(ApiError) as e:
        connections.encrypt("secret-token")
    assert e.value.status == 503


def test_invalid_key_is_refused(monkeypatch):
    monkeypatch.setattr(config, "CONNECTIONS_KEY", "not-a-fernet-key")
    with pytest.raises(ApiError):
        connections.encrypt("x")


def test_encryption_round_trip():
    enc = connections.encrypt("ya29.secret")
    assert "ya29" not in enc and connections.decrypt(enc) == "ya29.secret"


@with_db
async def test_list_states_and_start_refuses_when_not_configured(db):
    u = uid()
    config.GOOGLE_CLIENT_SECRET = ""  # the autouse fixture restores it
    got = {c["provider"]: c["status"] for c in await connections.list_all(u)}
    assert got == {"gdrive": "not_configured", "gmail": "not_configured", "youtube": "not_configured",
                   "instagram": "not_configured", "canva": "not_configured", "tiktok": "not_configured"}
    with pytest.raises(ApiError) as e:
        await connections.start(u, "gdrive")
    assert e.value.status == 409 and "administrator" in e.value.message
    with pytest.raises(ApiError):
        await connections.start(u, "dropbox")


@with_db
async def test_list_tells_the_admin_what_is_missing_without_exposing_values(db):
    config.GOOGLE_CLIENT_ID = ""
    config.CONNECTIONS_KEY = ""
    got = {c["provider"]: c for c in await connections.list_all(uid())}
    g = got["gdrive"]
    assert g["redirect_uri"] == got["gmail"]["redirect_uri"] == "http://localhost:5173/bff/api/connections/google/callback"
    filled = lambda c: {i["env"]: i["filled"] for i in c["setup"]}  # noqa: E731
    assert filled(g) == {"GOOGLE_CLIENT_ID": False, "GOOGLE_CLIENT_SECRET": True, "CONNECTIONS_KEY": False}
    assert "gsecret" not in json.dumps(got)  # only filled / not filled


# ---------- start: consent address, state, PKCE ----------

@with_db
async def test_google_consent_url_has_state_pkce_and_exact_scopes(db):
    u = uid()
    q = qs((await connections.start(u, "gdrive"))["url"])
    assert q["client_id"] == "gid" and q["response_type"] == "code" and q["access_type"] == "offline"
    assert q["redirect_uri"] == "http://localhost:5173/bff/api/connections/google/callback"
    assert q["scope"].split() == ["openid", "email", "https://www.googleapis.com/auth/drive"]
    assert q["code_challenge_method"] == "S256" and len(q["state"]) >= 40
    row = await db.q1("select * from oauth_states where user_id = %s", u)
    assert row["state_hash"] != q["state"] and row["provider"] == "gdrive"  # only the hash is stored
    expected = base64.urlsafe_b64encode(hashlib.sha256(row["verifier"].encode()).digest()).rstrip(b"=").decode()
    assert q["code_challenge"] == expected
    gm = qs((await connections.start(u, "gmail"))["url"])
    assert gm["scope"].split() == ["openid", "email", "https://www.googleapis.com/auth/gmail.compose", "https://www.googleapis.com/auth/gmail.readonly",
                              "https://www.googleapis.com/auth/gmail.modify", "https://www.googleapis.com/auth/gmail.send"]


# ---------- K7: YouTube and TikTok ----------

def test_youtube_and_tiktok_are_offered_with_the_right_scopes(monkeypatch):
    async def q(*_a, **_k):
        return []
    async def q1(*_a, **_k):
        return None
    async def ex(*_a, **_k):
        return None
    monkeypatch.setattr(connections.db, "q", q)
    monkeypatch.setattr(connections.db, "q1", q1)
    monkeypatch.setattr(connections.db, "ex", ex)

    got = {c["provider"]: c for c in asyncio.run(connections.list_all("u1"))}
    assert got["youtube"]["status"] == "disconnected"  # google client + storage key are configured
    assert got["tiktok"]["status"] == "not_configured"
    assert got["youtube"]["redirect_uri"] == "http://localhost:5173/bff/api/connections/google/callback"
    assert got["tiktok"]["redirect_uri"] == "http://localhost:5173/bff/api/connections/tiktok/callback"
    assert {i["env"] for i in got["tiktok"]["setup"]} == {"TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "CONNECTIONS_KEY"}

    yt = qs(asyncio.run(connections.start("u1", "youtube"))["url"])
    assert yt["client_id"] == "gid" and yt["redirect_uri"] == "http://localhost:5173/bff/api/connections/google/callback"
    assert yt["scope"].split() == ["openid", "email", connections.YOUTUBE_SCOPE, connections.YOUTUBE_MANAGE_SCOPE]
    assert yt["access_type"] == "offline" and yt["code_challenge_method"] == "S256"

    with pytest.raises(ApiError) as e:
        asyncio.run(connections.start("u1", "tiktok"))
    assert e.value.status == 409 and "administrator" in e.value.message

    monkeypatch.setattr(config, "TIKTOK_CLIENT_KEY", "tk-key")
    monkeypatch.setattr(config, "TIKTOK_CLIENT_SECRET", "tk-secret")
    tt = qs(asyncio.run(connections.start("u1", "tiktok"))["url"])
    assert tt["client_key"] == "tk-key" and tt["scope"] == "user.info.basic,video.upload"
    assert tt["redirect_uri"] == "http://localhost:5173/bff/api/connections/tiktok/callback" and len(tt["state"]) >= 40


def test_youtube_and_tiktok_callbacks_store_the_account_name(monkeypatch):
    now = datetime.now(timezone.utc) + timedelta(minutes=5)
    pending = {"provider": "youtube"}
    inserted: list[tuple] = []

    async def q1(sql, *_p):
        if "delete from oauth_states" in " ".join(sql.lower().split()):
            return {"provider": pending["provider"], "user_id": "u1", "verifier": "ver", "expires_at": now}
        return None

    async def ex(sql, *params):
        if "insert into connections" in " ".join(sql.lower().split()):
            inserted.append(params)

    monkeypatch.setattr(connections.db, "q1", q1)
    monkeypatch.setattr(connections.db, "ex", ex)

    with respx.mock(assert_all_called=True) as mock:
        mock.post(connections.GOOGLE_TOKEN).respond(200, json=google_ok(f"openid {connections.YOUTUBE_SCOPE}"))
        mock.get(connections.GOOGLE_USERINFO).respond(200, json={"email": "owner@example.com"})
        url = asyncio.run(connections.callback("u1", "google", {"code": "c", "state": "s"}))
    assert "connect=ok" in url and "app=youtube" in url
    assert inserted[0][1] == "youtube" and inserted[0][6] == "owner@example.com"  # the Google account that granted it
    assert inserted[0][7] == json.dumps({})  # no channel lookup: the upload-only scope cannot read it

    pending["provider"] = "tiktok"
    monkeypatch.setattr(config, "TIKTOK_CLIENT_KEY", "tk-key")
    monkeypatch.setattr(config, "TIKTOK_CLIENT_SECRET", "tk-secret")
    with respx.mock(assert_all_called=True) as mock:
        mock.post(connections.TIKTOK_TOKEN).respond(200, json={
            "access_token": "tt-at", "refresh_token": "tt-rt", "expires_in": 3600,
            "open_id": "open-1", "scope": "user.info.basic,video.upload",
        })
        mock.get(connections.TIKTOK_USERINFO).respond(200, json={"data": {"user": {"username": "colorbox.id", "display_name": "Colorbox"}}})
        url = asyncio.run(connections.callback("u1", "tiktok", {"code": "c", "state": "s"}))
    assert "connect=ok" in url and "app=tiktok" in url
    assert inserted[1][1] == "tiktok" and inserted[1][6] == "@colorbox.id"
    assert set(inserted[1][5]) == {"user.info.basic", "video.upload"}  # the granted scope is what is stored


def test_tiktok_refresh_rotates_the_stored_refresh_token(monkeypatch):
    row = {"access_enc": connections.encrypt("old-at"), "refresh_enc": connections.encrypt("old-rt"),
           "expires_at": datetime.now(timezone.utc) - timedelta(minutes=1), "status": "connected"}
    saved: dict = {}

    async def q1(_sql, *_p):
        return dict(row)

    async def ex(_sql, access_enc, _exp, refresh_enc, _uid, _provider):
        saved.update(access=connections.decrypt(access_enc), refresh=connections.decrypt(refresh_enc))

    monkeypatch.setattr(connections.db, "q1", q1)
    monkeypatch.setattr(connections.db, "ex", ex)
    with respx.mock(assert_all_called=True) as mock:
        mock.post(connections.TIKTOK_TOKEN).respond(200, json={
            "access_token": "new-at", "refresh_token": "new-rt", "expires_in": 3600,
        })
        tok = asyncio.run(connections.access_token("u1", "tiktok"))
    assert tok == "new-at" and saved == {"access": "new-at", "refresh": "new-rt"}


# ---------- callback: state ----------

@with_db
async def test_state_wrong_user_expired_reused_and_wrong_family(db):
    a, b = uid(), uid()
    # wrong user
    s = await consent(a, "gdrive")
    assert "reason=state" in await connections.callback(b, "google", {"code": "c", "state": s})
    # a consumed state cannot be used again, not even by the right user
    assert "reason=state" in await connections.callback(a, "google", {"code": "c", "state": s})
    # expired
    s = await consent(a, "gdrive")
    await db.ex("update oauth_states set expires_at = now() - interval '1 minute' where user_id = %s", a)
    assert "reason=state" in await connections.callback(a, "google", {"code": "c", "state": s})
    # a Google state does not finish another family's callback
    s = await consent(a, "gdrive")
    assert "reason=state" in await connections.callback(a, "other", {"code": "c", "state": s})
    # unknown or missing
    assert "reason=state" in await connections.callback(a, "google", {"code": "c", "state": "nope"})
    assert "reason=state" in await connections.callback(a, "google", {"code": "c"})
    assert not await db.q1("select 1 from connections where user_id in (%s, %s)", a, b)


@with_db
async def test_user_denying_consent_stores_nothing(db):
    u = uid()
    s = await consent(u, "gdrive")
    url = await connections.callback(u, "google", {"error": "access_denied", "state": s})
    assert "connect=error" in url and "reason=denied" in url and "app=gdrive" in url
    assert not await db.q1("select 1 from connections where user_id = %s", u)


# ---------- callback: exchange and storage ----------

@with_db
async def test_callback_stores_encrypted_tokens_with_pkce_verifier(db):
    u = uid()
    state = await consent(u, "gdrive")
    verifier = (await db.q1("select verifier from oauth_states where user_id = %s", u))["verifier"]
    with respx.mock:
        tok = respx.post(connections.GOOGLE_TOKEN).respond(json=google_ok(DRIVE_SCOPE))
        info = respx.get(connections.GOOGLE_USERINFO).respond(json={"email": "owner@example.com"})
        url = await connections.callback(u, "google", {"code": "the-code", "state": state})
    assert url.startswith("http://localhost:5173/#/aplikasi?") and "connect=ok" in url and "app=gdrive" in url
    sent = parse_qs(tok.calls[0].request.content.decode())
    assert sent["code_verifier"] == [verifier] and sent["code"] == ["the-code"] and sent["grant_type"] == ["authorization_code"]
    assert info.calls[0].request.headers["authorization"] == "Bearer at-1"
    row = await db.q1("select * from connections where user_id = %s", u)
    assert "at-1" not in json.dumps(row, default=str) and "rt-1" not in json.dumps(row, default=str)  # no plaintext in the database
    assert connections.decrypt(row["access_enc"]) == "at-1" and connections.decrypt(row["refresh_enc"]) == "rt-1"
    assert row["account"] == "owner@example.com" and "https://www.googleapis.com/auth/drive" in row["scopes"]
    assert row["expires_at"] > datetime.now(timezone.utc) + timedelta(minutes=50)
    got = {c["provider"]: c for c in await connections.list_all(u)}
    assert got["gdrive"]["status"] == "connected" and got["gdrive"]["account"] == "owner@example.com"
    assert got["gmail"]["status"] == "disconnected"


@with_db
async def test_callback_without_the_needed_permission_stores_nothing(db):
    u = uid()
    url = await connect_google(u, "gdrive", scope="openid email")  # the person unticked the Drive permission
    assert "reason=scope" in url
    assert not await db.q1("select 1 from connections where user_id = %s", u)


@with_db
async def test_callback_token_failure_is_an_error_not_a_connection(db):
    u = uid()
    state = await consent(u, "gdrive")
    with respx.mock:
        respx.post(connections.GOOGLE_TOKEN).respond(400, json={"error": "invalid_grant"})
        url = await connections.callback(u, "google", {"code": "bad", "state": state})
    assert "reason=exchange" in url and not await db.q1("select 1 from connections where user_id = %s", u)


# ---------- refresh, revoked, disconnect, scoping ----------

@with_db
async def test_expired_access_token_is_refreshed(db):
    u = uid()
    await connect_google(u)
    await db.ex("update connections set expires_at = now() - interval '1 minute' where user_id = %s", u)
    with respx.mock:
        r = respx.post(connections.GOOGLE_TOKEN).respond(json={"access_token": "at-2", "expires_in": 3600})
        assert await connections.access_token(u, "gdrive") == "at-2"
    assert parse_qs(r.calls[0].request.content.decode())["refresh_token"] == ["rt-1"]
    row = await db.q1("select * from connections where user_id = %s", u)
    assert connections.decrypt(row["access_enc"]) == "at-2" and connections.decrypt(row["refresh_enc"]) == "rt-1" and row["status"] == "connected"
    with respx.mock:  # still valid: no network call
        assert await connections.access_token(u, "gdrive") == "at-2"


@with_db
async def test_revoked_refresh_token_needs_reconnect(db):
    u = uid()
    await connect_google(u)
    await db.ex("update connections set expires_at = now() - interval '1 minute' where user_id = %s", u)
    with respx.mock:
        respx.post(connections.GOOGLE_TOKEN).respond(400, json={"error": "invalid_grant"})
        with pytest.raises(ApiError) as e:
            await connections.access_token(u, "gdrive")
    assert e.value.status == 409 and e.value.extra["needs"] == "reconnect" and "disambungkan ulang" in e.value.message
    assert {c["provider"]: c["status"] for c in await connections.list_all(u)}["gdrive"] == "reconnect"
    with respx.mock:  # marked: no more attempts against Google
        with pytest.raises(ApiError):
            await connections.access_token(u, "gdrive")
    state = await consent(u, "gdrive")  # connecting again fixes it
    with respx.mock:
        respx.post(connections.GOOGLE_TOKEN).respond(json=google_ok(DRIVE_SCOPE, refresh="rt-9"))
        respx.get(connections.GOOGLE_USERINFO).respond(json={"email": "owner@example.com"})
        await connections.callback(u, "google", {"code": "c", "state": state})
    assert {c["provider"]: c["status"] for c in await connections.list_all(u)}["gdrive"] == "connected"


@with_db
async def test_provider_401_marks_reconnect(db):
    u = uid()
    await connect_google(u)
    with respx.mock:
        respx.get(f"{integrations.DRIVE_API}/files").respond(401, json={})
        with pytest.raises(ApiError) as e:
            await integrations.drive_list(u)
    assert e.value.extra["needs"] == "reconnect"
    assert {c["provider"]: c["status"] for c in await connections.list_all(u)}["gdrive"] == "reconnect"


@with_db
async def test_disconnect_revokes_and_deletes_unless_the_other_google_connection_needs_the_grant(db):
    u = uid()
    await connect_google(u, "gdrive")
    await connect_google(u, "gmail", GMAIL_SCOPE)
    await connect_google(u, "youtube", f"openid {connections.YOUTUBE_SCOPE}")
    with respx.mock:
        revoke = respx.post(connections.GOOGLE_REVOKE).respond(200)
        await connections.disconnect(u, "gdrive")
        assert not revoke.called  # Gmail and YouTube still use the same Google grant
        await connections.disconnect(u, "gmail")
        assert not revoke.called
        await connections.disconnect(u, "youtube")
        assert revoke.called and parse_qs(revoke.calls[0].request.content.decode())["token"] == ["rt-1"]
    assert not await db.q1("select 1 from connections where user_id = %s", u)
    with respx.mock:  # unreachable provider: tokens are still deleted
        await connect_google(u)
        respx.post(connections.GOOGLE_REVOKE).mock(side_effect=httpx.ConnectError("down"))
        await connections.disconnect(u, "gdrive")
    assert not await db.q1("select 1 from connections where user_id = %s", u)


@with_db
async def test_connections_are_per_user(db):
    a, b = uid(), uid()
    await connect_google(a)
    assert await connections.access_token(a, "gdrive") == "at-1"
    with pytest.raises(ApiError) as e:
        await connections.access_token(b, "gdrive")
    assert e.value.extra["needs"] == "connect"
    assert {c["provider"]: c["status"] for c in await connections.list_all(b)}["gdrive"] == "disconnected"
    await connections.disconnect(b, "gdrive")  # B cannot delete A's connection
    assert await connections.is_connected(a, "gdrive")


# ---------- Drive ----------

def test_drive_type_mapping():
    assert integrations.drive_kind("application/vnd.google-apps.document") == "Google Docs"
    assert integrations.drive_kind("application/vnd.google-apps.spreadsheet") == "Google Sheets"
    assert integrations.drive_kind("application/pdf") == "PDF"
    assert integrations.drive_kind(integrations.DOCX) == "Word"
    assert integrations.drive_kind(kb.XLSX) == "Excel"
    assert integrations.drive_kind("application/vnd.google-apps.folder") is None
    assert integrations.drive_kind("image/png") is None
    assert integrations.drive_file_id("https://docs.google.com/document/d/AbC_123-x/edit") == "AbC_123-x"
    assert integrations.drive_file_id("https://drive.google.com/open?id=FILE-id_9") == "FILE-id_9"


@with_db
async def test_drive_list_query_and_filter(db):
    u = uid()
    await connect_google(u)
    with respx.mock:
        r = respx.get(f"{integrations.DRIVE_API}/files").respond(json={"nextPageToken": "n2", "files": [
            {"id": "f1", "name": "Katalog", "mimeType": "application/vnd.google-apps.document", "modifiedTime": "2026-11-10T01:00:00Z"},
            {"id": "f2", "name": "foto", "mimeType": "image/png"},
            {"id": "f3", "name": "Laporan.pdf", "mimeType": "application/pdf", "size": "2048"}]})
        out = await integrations.drive_list(u, "o'brien", None)
    q = qs(str(r.calls[0].request.url))
    assert "name contains 'o\\'brien'" in q["q"] and "trashed = false" in q["q"]
    assert r.calls[0].request.headers["authorization"] == "Bearer at-1"
    assert [f["id"] for f in out["files"]] == ["f1", "f3"] and out["next"] == "n2" and out["files"][1]["size"] == 2048


@with_db
async def test_drive_import_exports_google_files_and_replaces_on_reimport(db):
    u = uid()
    await connect_google(u)
    base = integrations.DRIVE_API
    with respx.mock:
        respx.get(f"{base}/files/doc11").respond(json={"id": "doc11", "name": "Katalog 2026", "mimeType": "application/vnd.google-apps.document",
                                                      "webViewLink": "https://docs.google.com/document/d/doc11/edit"})
        respx.get(f"{base}/files/sheet1").respond(json={"id": "sheet1", "name": "Harga", "mimeType": "application/vnd.google-apps.spreadsheet"})
        doc = respx.get(f"{base}/files/doc11/export").respond(text="﻿Kaos polos tersedia ukuran S M L.")
        sheet = respx.get(f"{base}/files/sheet1/export").respond(content=xlsx_bytes({"Harga": [["produk", "harga"], ["Kaos", 75000]], "Stok": [["produk", "sisa"], ["Kaos", 12]]}))
        res = await integrations.drive_import(u, ["doc11", "sheet1"])
        assert qs(str(doc.calls[0].request.url))["mimeType"] == "text/plain"
        assert qs(str(sheet.calls[0].request.url))["mimeType"] == kb.XLSX
        sheet_text = (await kb.get_text(u, res[1]["id"]))["text"]
        assert "Kaos | 75000" in sheet_text and "Lembar: Stok" in sheet_text and "Kaos | 12" in sheet_text  # every sheet
        assert [r["status"] for r in res] == ["ready", "ready"] and res[0]["kind"] == "gdrive" and res[0]["refreshable"]
        assert res[0]["source"] == "https://docs.google.com/document/d/doc11/edit"
        again = await integrations.refresh_item(u, res[0]["id"])  # "Perbarui" replaces, never duplicates
    assert again["id"] != res[0]["id"]
    assert (await db.q1("select count(*)::int as n from kb_items where user_id = %s and ext_id = 'doc11'", u))["n"] == 1
    assert "Kaos polos" in (await db.q1("select text from kb_chunks where item_id = %s", again["id"]))["text"]


@with_db
async def test_drive_import_limits_and_types(db):
    u = uid()
    await connect_google(u)
    base = integrations.DRIVE_API
    with respx.mock:
        respx.get(f"{base}/files/big11").respond(json={"id": "big11", "name": "besar.pdf", "mimeType": "application/pdf", "size": str(kb.MAX_FILE_BYTES + 1)})
        media = respx.get(f"{base}/files/big11", params={"alt": "media"}).respond(content=b"%PDF")
        respx.get(f"{base}/files/img11").respond(json={"id": "img11", "name": "foto.png", "mimeType": "image/png"})
        respx.get(f"{base}/files/txt11").respond(json={"id": "txt11", "name": "catatan", "mimeType": "text/plain", "size": "20"})
        respx.get(f"{base}/files/txt11", params={"alt": "media"}).respond(content="Catatan rapat hari ini".encode())
        respx.get(f"{base}/files/xls11").respond(json={"id": "xls11", "name": "kas.xls", "mimeType": "application/vnd.ms-excel"})
        respx.get(f"{base}/files/xlx11", params={"alt": "media"}).respond(content=xlsx_bytes({"Kas": [["Hari", "Masuk"], ["Senin", 250000]]}))  # before the metadata route, which matches any params
        respx.get(f"{base}/files/xlx11").respond(json={"id": "xlx11", "name": "Kas Toko", "mimeType": kb.XLSX, "size": "9000"})
        respx.get(f"{base}/files/hug11").respond(json={"id": "hug11", "name": "Dokumen", "mimeType": "application/vnd.google-apps.document"})
        respx.get(f"{base}/files/hug11/export").respond(content=b"x" * (kb.MAX_PAGE_BYTES + 1))
        res = await integrations.drive_import(u, ["big11", "img11", "txt11", "hug11", "xls11", "xlx11"])
    assert not media.called  # rejected from the metadata, never downloaded
    by = {r["name"]: r for r in res}
    assert "terlalu besar" in by["big11"]["error"] and "belum didukung" in by["img11"]["error"] and "terlalu besar" in by["hug11"]["error"]
    assert by["catatan"]["status"] == "ready"  # name got the .txt extension for the shared extractor
    assert by["Kas Toko"]["status"] == "ready" and ".xlsx" in by["xls11"]["error"]
    assert not await db.q1("select 1 from kb_items where user_id = %s and name in ('besar.pdf', 'foto.png')", u)


@with_db
async def test_import_requires_connection_and_scopes_refresh_to_the_owner(db):
    a, b = uid(), uid()
    with pytest.raises(ApiError) as e:
        await integrations.drive_import(a, ["doc1x"])
    assert e.value.extra["needs"] == "connect"
    with pytest.raises(ApiError):
        await integrations.drive_import(a, [])
    with pytest.raises(ApiError):
        await integrations.drive_import(a, ["../etc"])
    await connect_google(a)
    with respx.mock:
        respx.get(f"{integrations.DRIVE_API}/files/doc1x").respond(json={"id": "doc1x", "name": "A", "mimeType": "application/vnd.google-apps.document"})
        respx.get(f"{integrations.DRIVE_API}/files/doc1x/export").respond(text="isi dokumen A")
        item = (await integrations.drive_import(a, ["doc1x"]))[0]
    with pytest.raises(ApiError) as e:
        await integrations.refresh_item(b, item["id"])
    assert e.value.status == 404
    plain = await kb.ingest_file(a, "x.txt", b"hello world")
    with pytest.raises(ApiError):  # only imported items can be refreshed
        await integrations.refresh_item(a, plain["id"])


@with_db
async def test_private_drive_link_in_chat_uses_the_connection(db):
    u = uid()
    url = "https://docs.google.com/document/d/priv123/edit"
    await connect_google(u)
    with respx.mock:
        respx.get(f"{integrations.DRIVE_API}/files/priv123").respond(json={"id": "priv123", "name": "Rahasia", "mimeType": "application/vnd.google-apps.document"})
        respx.get(f"{integrations.DRIVE_API}/files/priv123/export").respond(text="isi pribadi")
        item = await kb.ingest_url(u, url)
    assert item["status"] == "ready" and item["name"] == "Rahasia" and item["kind"] == "gdrive"


def test_drive_needs_connect_message_is_kept():
    assert "tanpa login" in kb.DRIVE_NEEDS_CONNECT and "Google Drive" in kb.DRIVE_NEEDS_CONNECT


# ---------- Gmail ----------

def test_draft_message_shape():
    raw = integrations.build_draft("budi@example.com, siti@example.com", "Penawaran\r\nBcc: x@evil.com", "Halo Budi,\nIni draf. Terima kasih é")
    assert "=" not in raw and "+" not in raw and "/" not in raw  # base64url, no standard-alphabet characters
    msg = email.message_from_bytes(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
    assert msg["To"] == "budi@example.com, siti@example.com" and msg["Subject"] == "Penawaran Bcc: x@evil.com" and msg["Bcc"] is None
    assert msg.get_content_charset() == "utf-8" and "Terima kasih é" in msg.get_payload(decode=True).decode()
    assert "To" not in email.message_from_bytes(base64.urlsafe_b64decode(integrations.build_draft("", "S", "isi") + "==="))


@pytest.mark.parametrize("to", ["bukan-email", "a@b", "a@b.com c", "x@y.com;;;z"])
def test_draft_rejects_bad_recipients(to):
    with pytest.raises(ApiError):
        integrations.build_draft(to, "s", "b")


@with_db
async def test_gmail_draft_request(db):
    u = uid()
    await connect_google(u, "gmail", GMAIL_SCOPE)
    with respx.mock:
        r = respx.post(f"{integrations.GMAIL_API}/users/me/drafts").respond(json={"id": "r-123", "message": {"id": "m1"}})
        out = await integrations.gmail_draft(u, "budi@example.com", "Halo", "Isi pesan")
    req = r.calls[0].request
    assert req.headers["authorization"] == "Bearer at-1"
    raw = json.loads(req.content)["message"]["raw"]
    assert email.message_from_bytes(base64.urlsafe_b64decode(raw))["Subject"] == "Halo"
    assert out["draft_id"] == "r-123" and out["url"].endswith("#drafts") and "owner%40example.com" in out["url"]
    with respx.mock:  # nothing but the drafts endpoint is ever called: no send
        send = respx.post(url__regex=r".*/(messages/send|drafts/.*/send)").respond(200)
        respx.post(f"{integrations.GMAIL_API}/users/me/drafts").respond(json={"id": "r-124"})
        await integrations.gmail_draft(u, "", "", "isi")
    assert not send.called
    with pytest.raises(ApiError) as e:  # a Drive-only user has no Gmail connection
        await integrations.gmail_draft(uid(), "a@b.com", "s", "b")
    assert e.value.extra["needs"] == "connect"


# ---------- provider errors and honest status ----------

def google_err(*reasons, code=403):
    return json.dumps({"error": {"code": code, "message": "secret detail", "errors": [{"reason": r} for r in reasons]}}).encode()


def test_403_body_is_mapped_to_what_the_user_can_do(caplog):
    e = integrations._denied("gdrive", "Google Drive", google_err("accessNotConfigured"))
    assert e.status == 503 and e.extra["needs"] == "admin" and e.message == "Layanan Google Drive belum diaktifkan oleh admin. Hubungi admin Anda."
    disabled = json.dumps({"error": {"status": "PERMISSION_DENIED", "details": [{"reason": "SERVICE_DISABLED"}]}}).encode()
    assert integrations._denied("gmail", "Gmail", disabled).extra["needs"] == "admin"
    e = integrations._denied("gdrive", "Google Drive", google_err("insufficientPermissions"))
    assert e.status == 403 and e.extra["needs"] == "reconnect" and e.message == "Izin Google Drive kurang. Sambungkan ulang dan centang semua izin."
    other = integrations._denied("gdrive", "Google Drive", google_err("rateLimitExceeded"))
    assert other.status == 403 and "needs" not in other.extra
    assert "menolak" in integrations._denied("gdrive", "Google Drive", b"not json").message
    assert "secret detail" not in caplog.text and "accessNotConfigured" in caplog.text  # reason is logged, the Google message is not


@pytest.fixture
def fake_drive(monkeypatch):
    """Drive connected for one user without a database: list_all and the token are stubbed, the provider call is real (respx)."""
    async def list_all(user_id):
        return [{"provider": "gdrive", "name": "Google Drive", "status": "connected", "connected_at": "t1"},
                {"provider": "gmail", "name": "Gmail", "status": "disconnected", "connected_at": None}]

    async def token(user_id, provider):
        return "at-1"
    monkeypatch.setattr(connections, "list_all", list_all)
    async def missing(user_id, provider):
        return list(missing_for.get(provider, []))
    missing_for = {}
    monkeypatch.setattr(connections, "access_token", token)
    monkeypatch.setattr(connections, "missing_scopes", missing)
    integrations._cache.clear()
    return missing_for


def test_disabled_api_makes_the_connection_broken_not_green(fake_drive):
    asyncio.run(_test_disabled_api_makes_the_connection_broken_not_green())


async def _test_disabled_api_makes_the_connection_broken_not_green():
    with respx.mock:
        r = respx.get(f"{integrations.DRIVE_API}/files").respond(403, content=google_err("accessNotConfigured"))
        got = {c["provider"]: c for c in await integrations.list_checked("u1")}
        d = got["gdrive"]
        assert d["status"] == "broken" and d["needs"] == "admin" and "belum diaktifkan oleh admin" in d["reason"]
        assert "secret detail" not in json.dumps(got)
        assert qs(str(r.calls[0].request.url))["pageSize"] == "1"
        await integrations.list_checked("u1")
        assert r.call_count == 1  # the verdict is cached for a minute
        with pytest.raises(ApiError) as e:
            await integrations.drive_list("u1")
        assert e.value.status == 503 and e.value.extra["needs"] == "admin"
    assert got["gmail"]["status"] == "disconnected"


def test_working_connection_is_checked_once_and_stays_connected(fake_drive):
    asyncio.run(_test_working_connection_is_checked_once_and_stays_connected())


async def _test_working_connection_is_checked_once_and_stays_connected():
    with respx.mock:
        r = respx.get(f"{integrations.DRIVE_API}/files").respond(json={"files": []})
        for _ in range(2):
            assert {c["provider"]: c["status"] for c in await integrations.list_checked("u1")}["gdrive"] == "connected"
        assert r.call_count == 1
        await integrations.list_checked("u1", fresh=True)
        assert r.call_count == 2
        r.respond(403, content=google_err("insufficientPermissions"))
        c = {c["provider"]: c for c in await integrations.list_checked("u1", fresh=True)}["gdrive"]
    assert c["status"] == "broken" and c["needs"] == "reconnect" and "Sambungkan ulang" in c["reason"]


def test_connected_without_the_new_permission_needs_scope_but_still_reads(fake_drive):
    fake_drive["gdrive"] = ["https://www.googleapis.com/auth/drive"]
    asyncio.run(_test_needs_scope(fake_drive))


async def _test_needs_scope(missing_for):
    with respx.mock:
        respx.get(f"{integrations.DRIVE_API}/files").respond(json={"files": []})
        d = {c["provider"]: c for c in await integrations.list_checked("u1")}["gdrive"]
        assert d["status"] == "needs_scope" and d["reason"] == integrations.NEEDS_SCOPE_REASON["gdrive"] and "needs" not in d
        assert "Agen tetap bisa mencari dan membaca" in d["reason"]
        assert (await integrations.drive_list("u1"))["files"] == []  # reading still works
        missing_for["gdrive"] = []  # reconnected with every permission
        assert {c["provider"]: c["status"] for c in await integrations.list_checked("u1")}["gdrive"] == "connected"
        missing_for["gdrive"] = ["x"]
        respx.get(f"{integrations.DRIVE_API}/files").respond(403, content=google_err("accessNotConfigured"))
        integrations._cache.clear()
        assert {c["provider"]: c["status"] for c in await integrations.list_checked("u1")}["gdrive"] == "broken"  # a failed check wins


def test_youtube_health_check_uses_a_call_the_upload_scope_allows(monkeypatch):
    """channels.list rejects youtube.upload, so the probe must not report a working connection as broken."""
    async def list_all(_uid):
        return [{"provider": "youtube", "name": "YouTube", "status": "connected", "connected_at": "t1"}]

    async def token(_uid, _provider):
        return "at-1"

    async def missing(_uid, _provider):
        return []

    monkeypatch.setattr(connections, "list_all", list_all)
    monkeypatch.setattr(connections, "access_token", token)
    monkeypatch.setattr(connections, "missing_scopes", missing)
    integrations._cache.clear()
    with respx.mock(assert_all_called=False) as mock:
        info = mock.get(connections.GOOGLE_USERINFO).respond(200, json={"email": "owner@example.com"})
        channels = mock.get("https://www.googleapis.com/youtube/v3/channels").respond(
            403, content=google_err("insufficientPermissions"))
        got = {c["provider"]: c for c in asyncio.run(integrations.list_checked("u1"))}
    assert got["youtube"]["status"] == "connected"
    assert info.called and not channels.called


def test_gmail_reason_and_missing_scopes_helper(monkeypatch):
    assert "merapikan dan mengirim email" in integrations.NEEDS_SCOPE_REASON["gmail"]
    rows = {"gdrive": {"scopes": ["openid", "https://www.googleapis.com/auth/drive.readonly"]},
            "gmail": {"scopes": [s for s in connections.PROVIDERS["gmail"][1] if s.startswith("https://") and not s.endswith("gmail.send")]}}

    async def q1(sql, user_id, provider):
        return rows.get(provider)
    monkeypatch.setattr(connections.db, "q1", q1)
    assert asyncio.run(connections.missing_scopes("u1", "gdrive")) == ["https://www.googleapis.com/auth/drive"]
    assert asyncio.run(connections.missing_scopes("u1", "gmail")) == ["https://www.googleapis.com/auth/gmail.send"]
    rows.clear()
    assert asyncio.run(connections.missing_scopes("u1", "gdrive")) == []


def test_notion_start_reaches_the_connector_route(monkeypatch, signed_in):
    """`/connections/notion/...` are literal routes: the OAuth `/connections/{provider}/start` must not shadow them."""
    from httpx import ASGITransport, AsyncClient

    from bff import apps, main

    async def fake_connect(app: str) -> dict:
        return {"url": f"https://login.example/{app}", "opened": True}

    async def fake_status(app: str) -> dict:
        return {"status": "not_connected", "waiting": False}

    monkeypatch.setattr(apps, "connect", fake_connect)
    monkeypatch.setattr(apps, "status", fake_status)

    async def go():
        async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://test") as client:
            return (await client.post("/api/connections/notion/start", headers=signed_in),
                    await client.get("/api/connections/notion/status", headers=signed_in))

    started, status = asyncio.run(go())
    assert started.status_code == 200 and started.json() == {"url": "https://login.example/notion", "opened": True}
    assert status.status_code == 200 and status.json()["status"] == "not_connected"
