"""Per-user connections (Google Drive, Gmail, Instagram, Canva, YouTube, TikTok): OAuth 2.0 flows run by the BFF.
Tokens are encrypted (Fernet, key CONNECTIONS_KEY) before they reach the database and are never logged.
What the connections are used for lives in integrations.py and social.py."""
import base64
import hashlib
import json
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken

from . import config, db
from .errors import ApiError

log = logging.getLogger("bff.connections")

STATE_TTL = timedelta(minutes=10)
HTTP_TIMEOUT = 15.0
GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE = "https://oauth2.googleapis.com/revoke"
GOOGLE_USERINFO = "https://openidconnect.googleapis.com/v1/userinfo"

INSTAGRAM_AUTH = "https://www.instagram.com/oauth/authorize"
INSTAGRAM_TOKEN = "https://api.instagram.com/oauth/access_token"
INSTAGRAM_GRAPH = "https://graph.instagram.com"
FB_AUTH = "https://www.facebook.com/v21.0/dialog/oauth"
FB_GRAPH = "https://graph.facebook.com/v21.0"

CANVA_AUTH = "https://www.canva.com/api/oauth/authorize"
CANVA_TOKEN = "https://api.canva.com/rest/v1/oauth/token"
CANVA_PROFILE = "https://api.canva.com/rest/v1/users/me/profile"

YOUTUBE_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
YOUTUBE_MANAGE_SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"

TIKTOK_AUTH = "https://www.tiktok.com/v2/auth/authorize/"
TIKTOK_TOKEN = "https://open.tiktokapis.com/v2/oauth/token/"
TIKTOK_REVOKE = "https://open.tiktokapis.com/v2/oauth/revoke/"
TIKTOK_USERINFO = "https://open.tiktokapis.com/v2/user/info/"

# provider -> (OAuth family, scopes asked, scope that must be granted)
PROVIDERS = {
    "gdrive": ("google", ["openid", "email", "https://www.googleapis.com/auth/drive"], "https://www.googleapis.com/auth/drive"),  # connections made with the old drive.readonly still read (import, drive_read); only writes ask to reconnect
    "gmail": ("google", ["openid", "email", "https://www.googleapis.com/auth/gmail.compose", "https://www.googleapis.com/auth/gmail.readonly", "https://www.googleapis.com/auth/gmail.modify", "https://www.googleapis.com/auth/gmail.send"], "https://www.googleapis.com/auth/gmail.compose"),
    "instagram": ("instagram", ["instagram_business_basic", "instagram_business_content_publish", "instagram_business_manage_insights"], "instagram_business_content_publish"),
    "canva": ("canva", ["design:content:read", "design:content:write", "design:meta:read", "asset:read", "asset:write", "profile:read"], "design:content:read"),
    # K7 + Sprint 7: YouTube upload + full channel/video/comment management (`youtube.force-ssl`).
    "youtube": ("google", ["openid", "email", YOUTUBE_SCOPE, YOUTUBE_MANAGE_SCOPE], YOUTUBE_SCOPE),
    # K7: draft/inbox upload (`video.upload`); `video.publish` needs an audited TikTok app.
    "tiktok": ("tiktok", ["user.info.basic", "video.upload"], "video.upload"),
}
NAMES = {"gdrive": "Google Drive", "gmail": "Gmail", "instagram": "Instagram", "canva": "Canva",
         "youtube": "YouTube", "tiktok": "TikTok"}
RECONNECT_MSG = "Sambungan {name} perlu disambungkan ulang. Buka Aplikasi, lalu pilih Hubungkan ulang."


def _client_creds(provider: str) -> tuple[str, str]:
    fam = PROVIDERS[provider][0]
    if fam == "instagram":
        return config.INSTAGRAM_APP_ID, config.INSTAGRAM_APP_SECRET
    if fam == "canva":
        return config.CANVA_CLIENT_ID, config.CANVA_CLIENT_SECRET
    if fam == "tiktok":
        return config.TIKTOK_CLIENT_KEY, config.TIKTOK_CLIENT_SECRET
    return config.GOOGLE_CLIENT_ID, config.GOOGLE_CLIENT_SECRET


def configured(provider: str) -> bool:
    """The administrator set the client credentials and the encryption key."""
    cid, secret = _client_creds(provider)
    return bool(cid and secret and config.CONNECTIONS_KEY)


# What the administrator must fill in, per OAuth family: (env name, plain label). Only "filled or not" is ever reported, never a value.
SETUP = {
    "google": [("GOOGLE_CLIENT_ID", "ID klien Google"), ("GOOGLE_CLIENT_SECRET", "Rahasia klien Google")],
    "instagram": [("INSTAGRAM_APP_ID", "ID aplikasi Instagram"), ("INSTAGRAM_APP_SECRET", "Rahasia aplikasi Instagram")],
    "canva": [("CANVA_CLIENT_ID", "ID klien Canva"), ("CANVA_CLIENT_SECRET", "Rahasia klien Canva")],
    "tiktok": [("TIKTOK_CLIENT_KEY", "Client key TikTok"), ("TIKTOK_CLIENT_SECRET", "Client secret TikTok")],
}
KEY_SETUP = ("CONNECTIONS_KEY", "Kunci enkripsi penyimpanan akun")


def setup_items(provider: str) -> list[dict]:
    """Each value the provider needs and whether it is filled (True/False only; no values, no validity check)."""
    items = SETUP[PROVIDERS[provider][0]] + [KEY_SETUP]
    return [{"env": env, "label": label, "filled": bool(getattr(config, env))} for env, label in items]


def redirect_uri(provider: str) -> str:
    return f"{config.PUBLIC_BASE_URL}/bff/api/connections/{PROVIDERS[provider][0]}/callback"


def app_url(query: dict) -> str:
    return f"{config.PUBLIC_BASE_URL}/#/aplikasi?{urlencode(query)}"


def _fernet() -> Fernet:
    if not config.CONNECTIONS_KEY:
        raise ApiError(503, "Sambungan akun belum diatur oleh administrator, jadi data akses tidak disimpan.")
    try:
        return Fernet(config.CONNECTIONS_KEY.encode())
    except ValueError:
        raise ApiError(503, "Kunci penyimpanan sambungan akun tidak valid. Hubungi administrator.")


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken:
        raise ApiError(409, "Data sambungan tidak bisa dibuka (kunci penyimpanan berubah). Hubungkan ulang akunnya.")


def _hash(state: str) -> str:
    return hashlib.sha256(state.encode()).hexdigest()


def _provider(provider: str) -> str:
    if provider not in PROVIDERS:
        raise ApiError(404, "Aplikasi ini tidak dikenal")
    return provider


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _challenge(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()

# ---------- list / start ----------


def _parse_meta(raw) -> dict:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            d = json.loads(raw)
            return d if isinstance(d, dict) else {}
        except ValueError:
            return {}
    return {}


async def list_all(user_id: str) -> list[dict]:
    rows = {r["provider"]: r for r in await db.q("select * from connections where user_id = %s", user_id)}
    out = []
    for p in PROVIDERS:
        r = rows.get(p)
        status = ("reconnect" if r["status"] == "reconnect" else "connected") if r else "disconnected"
        if not configured(p) and not r:
            status = "not_configured"
        account = r["account"] if r else None
        if p == "instagram" and r:
            meta = _parse_meta(r.get("meta"))
            uname = str(meta.get("username") or (account or "")).lstrip("@")
            acct_type = str(meta.get("account_type") or "BUSINESS").upper()
            account = {"username": uname, "type": acct_type} if uname else None
        out.append({"provider": p, "name": NAMES[p], "status": status, "configured": configured(p),
                    "account": account, "connected_at": r["created_at"] if r else None,
                    "redirect_uri": redirect_uri(p), "setup": setup_items(p)})
    return out


async def start(user_id: str, provider: str) -> dict:
    """The consent address to send the browser to. Needs the client credentials and the encryption key."""
    _provider(provider)
    if not configured(provider):
        raise ApiError(409, f"{NAMES[provider]} belum diatur oleh administrator.")
    fam, scopes, _ = PROVIDERS[provider]
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)  # PKCE (S256)
    await db.ex("delete from oauth_states where expires_at < now()")
    await db.ex("insert into oauth_states (state_hash, user_id, provider, verifier, expires_at) values (%s, %s, %s, %s, %s)",
                _hash(state), user_id, provider, verifier, _now() + STATE_TTL)
    cid, _ = _client_creds(provider)
    if fam == "instagram":
        if config.INSTAGRAM_LOGIN_MODE in ("facebook", "fb"):
            q = {
                "client_id": cid,
                "redirect_uri": redirect_uri(provider),
                "response_type": "code",
                "scope": "instagram_basic,instagram_content_publish,pages_show_list,pages_read_engagement,business_management",
                "state": state,
            }
            return {"url": f"{FB_AUTH}?{urlencode(q)}"}
        if config.INSTAGRAM_LOGIN_CONFIG_ID:
            q = {
                "client_id": cid,
                "redirect_uri": redirect_uri(provider),
                "response_type": "code",
                "config_id": config.INSTAGRAM_LOGIN_CONFIG_ID,
                "override_default_response_type": "true",
                "state": state,
            }
            return {"url": f"{FB_AUTH}?{urlencode(q)}"}
        q = {"client_id": cid, "redirect_uri": redirect_uri(provider), "response_type": "code",
             "scope": ",".join(scopes), "state": state}
        return {"url": f"{INSTAGRAM_AUTH}?{urlencode(q)}"}
    if fam == "canva":
        q = {"client_id": cid, "redirect_uri": redirect_uri(provider), "response_type": "code",
             "scope": " ".join(scopes), "state": state, "code_challenge": _challenge(verifier), "code_challenge_method": "S256"}
        return {"url": f"{CANVA_AUTH}?{urlencode(q)}"}
    if fam == "tiktok":
        # TikTok's token endpoint does not take a PKCE verifier: the state row still protects the callback.
        q = {"client_key": cid, "redirect_uri": redirect_uri(provider), "response_type": "code",
             "scope": ",".join(scopes), "state": state}
        return {"url": f"{TIKTOK_AUTH}?{urlencode(q)}"}
    q = {"client_id": cid, "redirect_uri": redirect_uri(provider), "response_type": "code", "scope": " ".join(scopes),
         "state": state, "code_challenge": _challenge(verifier), "code_challenge_method": "S256",
         "access_type": "offline", "prompt": "consent"}
    return {"url": f"{GOOGLE_AUTH}?{urlencode(q)}"}

# ---------- callback ----------


async def _take_state(user_id: str | None, family: str, state: str | None) -> dict | None:
    """Single use: the row is deleted whether or not it is valid. Valid = known, not expired, this OAuth
    family; when `user_id` is given (tests, in-app calls) it must match the row's user. The public callback
    passes None and takes the identity from the unguessable state itself."""
    if not state:
        return None
    row = await db.q1("delete from oauth_states where state_hash = %s returning *", _hash(state))
    if not row or row["expires_at"] < _now() or PROVIDERS.get(row["provider"], ("",))[0] != family:  # .get: a pending state from the removed Notion flow
        return None
    if user_id is not None and row["user_id"] != user_id:
        return None
    return row


async def callback(user_id: str | None, family: str, params: dict) -> str:
    """Finish a consent and return the app address to send the browser back to (query: connect=ok|error, app, reason)."""
    row = await _take_state(user_id, family, params.get("state"))
    if not row:
        return app_url({"connect": "error", "reason": "state"})
    user_id = row["user_id"]
    provider = row["provider"]
    fail = lambda reason: app_url({"connect": "error", "app": provider, "reason": reason})  # noqa: E731
    if params.get("error") or not params.get("code"):
        return fail("denied")
    try:
        if family == "instagram":
            tokens = await _exchange_instagram(provider, params["code"])
        elif family == "canva":
            tokens = await _exchange_canva(provider, params["code"], row["verifier"])
        elif family == "tiktok":
            tokens = await _exchange_tiktok(provider, params["code"])
        else:
            tokens = await _exchange_google(provider, params["code"], row["verifier"])
    except ApiError as e:
        return fail(e.extra.get("reason", "exchange"))
    except httpx.HTTPError:
        return fail("exchange")
    scopes, need = tokens["scopes"], PROVIDERS[provider][2]
    if need and scopes and need not in scopes:  # the consent screen lets people untick a permission
        return fail("scope")
    meta_json = json.dumps(tokens.get("meta") or {})
    await db.ex(
        "insert into connections (user_id, provider, access_enc, refresh_enc, expires_at, scopes, account, meta, status) "
        "values (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, 'connected') on conflict (user_id, provider) do update set "
        "access_enc = excluded.access_enc, refresh_enc = excluded.refresh_enc, expires_at = excluded.expires_at, "
        "scopes = excluded.scopes, account = excluded.account, meta = excluded.meta, status = 'connected', created_at = now(), updated_at = now()",
        user_id, provider, encrypt(tokens["access"]), encrypt(tokens["refresh"]) if tokens["refresh"] else None,
        tokens["expires_at"], scopes, tokens["account"], meta_json)
    return app_url({"connect": "ok", "app": provider})


def _expiry(data: dict) -> datetime | None:
    try:
        return _now() + timedelta(seconds=int(data["expires_in"]))
    except (KeyError, TypeError, ValueError):
        return None


async def _exchange_google(provider: str, code: str, verifier: str) -> dict:
    cid, secret = _client_creds(provider)
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
        r = await c.post(GOOGLE_TOKEN, data={"code": code, "client_id": cid, "client_secret": secret, "redirect_uri": redirect_uri(provider),
                                             "grant_type": "authorization_code", "code_verifier": verifier})
        if r.status_code != 200 or not r.json().get("access_token"):
            raise ApiError(502, "exchange", reason="exchange")
        d = r.json()
        headers = {"Authorization": f"Bearer {d['access_token']}"}
        u = await c.get(GOOGLE_USERINFO, headers=headers)
        account = u.json().get("email") if u.status_code == 200 else None
        # No channel lookup: the upload-only grant has no permission for channels.list, and a call
        # that always fails would only hide the account name behind an error.
        meta: dict = {}
    return {"access": d["access_token"], "refresh": d.get("refresh_token"), "expires_at": _expiry(d),
            "scopes": (d.get("scope") or "").split(), "account": account, "meta": meta}


def _meta_err(resp: httpx.Response) -> str:
    try:
        err = resp.json().get("error") or {}
        if isinstance(err, dict):
            return f"status={resp.status_code} code={err.get('code')} type={err.get('type')} msg={err.get('message')}"
    except Exception:
        pass
    return f"status={resp.status_code}"


async def _exchange_instagram_unified(provider: str, clean_code: str, cid: str, secret: str) -> dict:
    """Exchange OAuth code from Meta Unified Login / Facebook Login for Business and resolve linked IG Business account."""
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
        r = await c.get(f"{FB_GRAPH}/oauth/access_token", params={
            "client_id": cid, "client_secret": secret,
            "redirect_uri": redirect_uri(provider), "code": clean_code,
        })
        if r.status_code != 200 or not r.json().get("access_token"):
            log.warning("IG unified token exchange failed: %s", _meta_err(r))
            raise ApiError(502, "exchange", reason="exchange")
        short = r.json()
        ll = await c.get(f"{FB_GRAPH}/oauth/access_token", params={
            "grant_type": "fb_exchange_token", "client_id": cid,
            "client_secret": secret, "fb_exchange_token": short["access_token"],
        })
        long_data = ll.json() if ll.status_code == 200 and ll.json().get("access_token") else short
        tok = long_data["access_token"]
        ig_id = ""
        username = ""
        page_id = ""

        # 1) Unified Login (SUAT) grants IG account IDs directly in debug_token.granular_scopes.
        dbg_resp = await c.get(f"{FB_GRAPH}/debug_token", params={
            "input_token": tok,
            "access_token": f"{cid}|{secret}",
        })
        if dbg_resp.status_code == 200:
            dbg_data = dbg_resp.json().get("data") or {}
            g_scopes = dbg_data.get("granular_scopes") or []
            for gs in g_scopes:
                if isinstance(gs, dict) and str(gs.get("scope") or "").startswith("instagram_") and gs.get("target_ids"):
                    ig_id = str(gs["target_ids"][0])
                    break
            if ig_id:
                ig_resp = await c.get(f"{FB_GRAPH}/{ig_id}", params={"fields": "id,username,name", "access_token": tok})
                if ig_resp.status_code == 200:
                    ig_j = ig_resp.json()
                    ig_id = str(ig_j.get("id") or ig_id)
                    username = str(ig_j.get("username") or "").lstrip("@")
                else:
                    log.warning("IG unified node lookup failed for %s: %s", ig_id, _meta_err(ig_resp))
            else:
                log.warning("IG unified debug_token has no instagram target_ids (scopes=%s)", [g.get("scope") for g in g_scopes if isinstance(g, dict)])
        else:
            log.warning("IG unified debug_token failed: %s", _meta_err(dbg_resp))

        # 2) Fallback: check owned_instagram_accounts on granted Business Portfolios.
        if not ig_id:
            biz_resp = await c.get(f"{FB_GRAPH}/me/businesses", params={
                "fields": "id,name,owned_instagram_accounts{id,username,name}",
                "access_token": tok,
            })
            if biz_resp.status_code == 200:
                for biz in biz_resp.json().get("data") or []:
                    accts = ((biz.get("owned_instagram_accounts") or {}).get("data") or []) if isinstance(biz, dict) else []
                    if accts and isinstance(accts[0], dict) and accts[0].get("id"):
                        ig_id = str(accts[0]["id"])
                        username = str(accts[0].get("username") or "").lstrip("@")
                        break
            else:
                log.warning("IG unified me/businesses failed: %s", _meta_err(biz_resp))

        # 3) Fallback: classic Facebook Login pages -> instagram_business_account.
        if not ig_id:
            pages_resp = await c.get(f"{FB_GRAPH}/me/accounts", params={
                "fields": "id,name,instagram_business_account{id,username,name}",
                "access_token": tok,
            })
            if pages_resp.status_code == 200:
                pages = pages_resp.json().get("data") or []
                for page in pages:
                    if isinstance(page, dict) and isinstance(page.get("instagram_business_account"), dict):
                        ig_acct = page["instagram_business_account"]
                        if ig_acct.get("id"):
                            ig_id = str(ig_acct["id"])
                            username = str(ig_acct.get("username") or "").lstrip("@")
                            page_id = str(page.get("id") or "")
                            break
            else:
                log.warning("IG unified me/accounts failed: %s", _meta_err(pages_resp))

        if not ig_id:
            log.warning("IG unified could not resolve any IG Business account from debug_token, me/businesses, or me/accounts")
            raise ApiError(
                422,
                "Belum ada akun Instagram Bisnis/Kreator yang dibagikan pada izin aplikasi.",
                reason="personal",
            )
    return {
        "access": tok,
        "refresh": None,
        "expires_at": _expiry(long_data) or (_now() + timedelta(days=60)),
        "scopes": list(PROVIDERS[provider][1]),
        "account": f"@{username}" if username else ig_id,
        "meta": {
            "ig_user_id": ig_id,
            "username": username,
            "account_type": "BUSINESS",
            "api_mode": "facebook_graph",
            "page_id": page_id,
        },
    }


async def _exchange_instagram(provider: str, code: str) -> dict:
    cid, secret = _client_creds(provider)
    clean_code = code.removesuffix("#_")
    if config.INSTAGRAM_LOGIN_MODE in ("facebook", "fb") or config.INSTAGRAM_LOGIN_CONFIG_ID:
        return await _exchange_instagram_unified(provider, clean_code, cid, secret)
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
        r = await c.post(INSTAGRAM_TOKEN, data={
            "client_id": cid, "client_secret": secret, "grant_type": "authorization_code",
            "redirect_uri": redirect_uri(provider), "code": clean_code,
        })
        if r.status_code != 200 or not r.json().get("access_token"):
            raise ApiError(502, "exchange", reason="exchange")
        short = r.json()
        ll = await c.get(f"{INSTAGRAM_GRAPH}/access_token", params={
            "grant_type": "ig_exchange_token", "client_secret": secret, "access_token": short["access_token"],
        })
        long_data = ll.json() if ll.status_code == 200 and ll.json().get("access_token") else short
        tok = long_data["access_token"]
        me_resp = await c.get(f"{INSTAGRAM_GRAPH}/v21.0/me", params={"fields": "id,username,account_type", "access_token": tok})
        if me_resp.status_code != 200:
            raise ApiError(502, "exchange", reason="exchange")
        me = me_resp.json()
        acct_type = str(me.get("account_type") or "").upper()
        if acct_type not in ("BUSINESS", "CREATOR"):
            raise ApiError(422, "Akun Instagram pribadi tidak didukung.", reason="personal")
        username = str(me.get("username") or "").lstrip("@")
        ig_id = str(me.get("id") or short.get("user_id") or "")
        perms = [str(x) for x in (short.get("permissions") or PROVIDERS[provider][1])]
    return {
        "access": tok,
        "refresh": None,
        "expires_at": _expiry(long_data) or (_now() + timedelta(days=60)),
        "scopes": perms,
        "account": f"@{username}" if username else ig_id,
        "meta": {"ig_user_id": ig_id, "username": username, "account_type": acct_type},
    }


async def _exchange_canva(provider: str, code: str, verifier: str) -> dict:
    cid, secret = _client_creds(provider)
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
        r = await c.post(
            CANVA_TOKEN,
            auth=(cid, secret),
            data={"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri(provider), "code_verifier": verifier},
        )
        if r.status_code != 200 or not r.json().get("access_token"):
            raise ApiError(502, "exchange", reason="exchange")
        d = r.json()
        tok = d["access_token"]
        prof = await c.get(CANVA_PROFILE, headers={"Authorization": f"Bearer {tok}"})
        pjson = prof.json().get("profile", prof.json()) if prof.status_code == 200 else {}
        display = pjson.get("display_name") or pjson.get("email") or "Canva"
    return {
        "access": tok,
        "refresh": d.get("refresh_token"),
        "expires_at": _expiry(d),
        "scopes": (d.get("scope") or "").split() or list(PROVIDERS[provider][1]),
        "account": str(display),
        "meta": {"display_name": str(display)},
    }


async def _exchange_tiktok(provider: str, code: str) -> dict:
    cid, secret = _client_creds(provider)
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
        r = await c.post(TIKTOK_TOKEN, data={
            "client_key": cid, "client_secret": secret, "code": code,
            "grant_type": "authorization_code", "redirect_uri": redirect_uri(provider),
        }, headers={"Content-Type": "application/x-www-form-urlencoded"})
        if r.status_code != 200 or not r.json().get("access_token"):
            raise ApiError(502, "exchange", reason="exchange")
        d = r.json()
        tok = d["access_token"]
        info = await c.get(TIKTOK_USERINFO, params={"fields": "display_name,username"},
                           headers={"Authorization": f"Bearer {tok}"})
        user = ((info.json().get("data") or {}).get("user") or {}) if info.status_code == 200 else {}
        username = str(user.get("username") or "").lstrip("@")
        display = str(user.get("display_name") or "").strip()
        account = f"@{username}" if username else (display or str(d.get("open_id") or "TikTok"))
    return {
        "access": tok,
        "refresh": d.get("refresh_token"),
        "expires_at": _expiry(d),
        # TikTok returns scopes comma-separated; the shared callback checks the required scope against this list.
        "scopes": [s for s in re.split(r"[,\s]+", str(d.get("scope") or "")) if s] or list(PROVIDERS[provider][1]),
        "account": account,
        "meta": {"username": username, "display_name": display, "open_id": str(d.get("open_id") or "")},
    }

# ---------- use ----------


async def access_token(user_id: str, provider: str) -> str:
    """A valid access token for the provider; tokens are refreshed when (nearly) expired.
    Raises 409 'perlu disambungkan ulang' when the user is not connected or the grant was revoked."""
    _provider(provider)
    row = await db.q1("select * from connections where user_id = %s and provider = %s", user_id, provider)
    if not row:
        raise ApiError(409, f"{NAMES[provider]} belum tersambung. Buka Aplikasi untuk menghubungkannya.", needs="connect")
    if row["status"] == "reconnect":
        raise ApiError(409, RECONNECT_MSG.format(name=NAMES[provider]), needs="reconnect")
    fam = PROVIDERS[provider][0]
    if fam == "instagram":
        # Instagram long-lived tokens last 60 days; refresh proactively inside the last 7 days.
        if not row["expires_at"] or row["expires_at"] - _now() > timedelta(days=7):
            return decrypt(row["access_enc"])
        return await _refresh_instagram(user_id, provider, row)
    if not row["expires_at"] or row["expires_at"] - _now() > timedelta(seconds=60):
        return decrypt(row["access_enc"])
    if fam == "canva":
        return await _refresh_canva(user_id, provider, row)
    if fam == "tiktok":
        return await _refresh_tiktok(user_id, provider, row)
    return await _refresh_google(user_id, provider, row)


async def _needs_reconnect(user_id: str, provider: str) -> ApiError:
    await db.ex("update connections set status = 'reconnect', updated_at = now() where user_id = %s and provider = %s", user_id, provider)
    return ApiError(409, RECONNECT_MSG.format(name=NAMES[provider]), needs="reconnect")


async def _refresh_google(user_id: str, provider: str, row: dict) -> str:
    if not row["refresh_enc"]:
        raise await _needs_reconnect(user_id, provider)
    cid, secret = _client_creds(provider)
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
            r = await c.post(GOOGLE_TOKEN, data={"client_id": cid, "client_secret": secret, "grant_type": "refresh_token",
                                                 "refresh_token": decrypt(row["refresh_enc"])})
    except httpx.HTTPError:
        raise ApiError(502, f"{NAMES[provider]} belum bisa dihubungi. Coba lagi sebentar.")
    if r.status_code in (400, 401):  # invalid_grant: revoked, expired in Testing mode, or password changed
        raise await _needs_reconnect(user_id, provider)
    d = r.json() if r.status_code == 200 else {}
    if not d.get("access_token"):
        raise ApiError(502, f"{NAMES[provider]} belum bisa dihubungi. Coba lagi sebentar.")
    await db.ex("update connections set access_enc = %s, expires_at = %s, refresh_enc = coalesce(%s, refresh_enc), updated_at = now() "
                "where user_id = %s and provider = %s",
                encrypt(d["access_token"]), _expiry(d), encrypt(d["refresh_token"]) if d.get("refresh_token") else None, user_id, provider)
    return d["access_token"]


async def _refresh_instagram(user_id: str, provider: str, row: dict) -> str:
    tok = decrypt(row["access_enc"])
    raw_meta = row.get("meta")
    meta = json.loads(raw_meta) if isinstance(raw_meta, str) and raw_meta else (raw_meta if isinstance(raw_meta, dict) else {})
    if meta.get("api_mode") == "facebook_graph":
        return tok
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
            r = await c.get(f"{INSTAGRAM_GRAPH}/refresh_access_token", params={"grant_type": "ig_refresh_token", "access_token": tok})
    except httpx.HTTPError:
        return tok if (row["expires_at"] and row["expires_at"] > _now()) else tok
    if r.status_code in (400, 401):
        raise await _needs_reconnect(user_id, provider)
    d = r.json() if r.status_code == 200 else {}
    if not d.get("access_token"):
        return tok
    await db.ex(
        "update connections set access_enc = %s, expires_at = %s, updated_at = now() where user_id = %s and provider = %s",
        encrypt(d["access_token"]), _expiry(d) or (_now() + timedelta(days=60)), user_id, provider,
    )
    return d["access_token"]


async def _refresh_canva(user_id: str, provider: str, row: dict) -> str:
    if not row["refresh_enc"]:
        raise await _needs_reconnect(user_id, provider)
    cid, secret = _client_creds(provider)
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
            r = await c.post(
                CANVA_TOKEN,
                auth=(cid, secret),
                data={"grant_type": "refresh_token", "refresh_token": decrypt(row["refresh_enc"])},
            )
    except httpx.HTTPError:
        raise ApiError(502, f"{NAMES[provider]} belum bisa dihubungi. Coba lagi sebentar.")
    if r.status_code in (400, 401):
        raise await _needs_reconnect(user_id, provider)
    d = r.json() if r.status_code == 200 else {}
    if not d.get("access_token"):
        raise ApiError(502, f"{NAMES[provider]} belum bisa dihubungi. Coba lagi sebentar.")
    await db.ex(
        "update connections set access_enc = %s, expires_at = %s, refresh_enc = coalesce(%s, refresh_enc), updated_at = now() "
        "where user_id = %s and provider = %s",
        encrypt(d["access_token"]), _expiry(d), encrypt(d["refresh_token"]) if d.get("refresh_token") else None, user_id, provider,
    )
    return d["access_token"]


async def _refresh_tiktok(user_id: str, provider: str, row: dict) -> str:
    if not row["refresh_enc"]:
        raise await _needs_reconnect(user_id, provider)
    cid, secret = _client_creds(provider)
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
            r = await c.post(TIKTOK_TOKEN, data={
                "client_key": cid, "client_secret": secret, "grant_type": "refresh_token",
                "refresh_token": decrypt(row["refresh_enc"]),
            }, headers={"Content-Type": "application/x-www-form-urlencoded"})
    except httpx.HTTPError:
        raise ApiError(502, f"{NAMES[provider]} belum bisa dihubungi. Coba lagi sebentar.")
    if r.status_code in (400, 401):
        raise await _needs_reconnect(user_id, provider)
    d = r.json() if r.status_code == 200 else {}
    if not d.get("access_token"):
        raise ApiError(502, f"{NAMES[provider]} belum bisa dihubungi. Coba lagi sebentar.")
    # TikTok rotates the refresh token: the old one stops working, so the new one must be stored.
    await db.ex(
        "update connections set access_enc = %s, expires_at = %s, refresh_enc = coalesce(%s, refresh_enc), updated_at = now() "
        "where user_id = %s and provider = %s",
        encrypt(d["access_token"]), _expiry(d), encrypt(d["refresh_token"]) if d.get("refresh_token") else None, user_id, provider,
    )
    return d["access_token"]


async def meta_of(user_id: str, provider: str) -> dict:
    row = await db.q1("select meta from connections where user_id = %s and provider = %s", user_id, provider)
    return _parse_meta((row or {}).get("meta"))


async def mark_reconnect(user_id: str, provider: str) -> None:
    """The provider answered 401 with a token we thought valid."""
    await db.ex("update connections set status = 'reconnect', updated_at = now() where user_id = %s and provider = %s", user_id, provider)


async def account_of(user_id: str, provider: str) -> str | None:
    row = await db.q1("select account from connections where user_id = %s and provider = %s", user_id, provider)
    return row["account"] if row else None


async def has_scope(user_id: str, provider: str, scope: str) -> bool:
    row = await db.q1("select scopes from connections where user_id = %s and provider = %s", user_id, provider)
    return bool(row) and scope in (row["scopes"] or [])


async def missing_scopes(user_id: str, provider: str) -> list[str]:
    """Permissions the provider asks for today that this saved consent lacks (empty when none, or when not connected)."""
    row = await db.q1("select scopes from connections where user_id = %s and provider = %s", user_id, provider)
    if not row:
        return []
    have = set(row["scopes"] or [])
    return [s for s in PROVIDERS[provider][1] if s.startswith("https://") and s not in have]


async def is_connected(user_id: str, provider: str) -> bool:
    return bool(await db.q1("select 1 as x from connections where user_id = %s and provider = %s and status = 'connected'", user_id, provider))

# ---------- disconnect ----------


async def disconnect(user_id: str, provider: str) -> None:
    """Revoke at the provider (best effort) and delete the stored tokens. Never fails because the provider is unreachable."""
    _provider(provider)
    row = await db.q1("delete from connections where user_id = %s and provider = %s returning *", user_id, provider)
    if not row:
        return
    try:
        if PROVIDERS[provider][0] == "google":
            async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
                # Google keeps one grant per client and user, so revoking would also cut the other Google connections.
                other = await db.q1(
                    "select 1 as x from connections where user_id = %s and provider in ('gdrive', 'gmail', 'youtube')", user_id
                )
                if not other:
                    await c.post(GOOGLE_REVOKE, data={"token": decrypt(row["refresh_enc"] or row["access_enc"])})
        elif PROVIDERS[provider][0] == "tiktok":
            async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
                cid, secret = _client_creds(provider)
                await c.post(TIKTOK_REVOKE, data={"client_key": cid, "client_secret": secret,
                                                  "token": decrypt(row["access_enc"])})
    except (httpx.HTTPError, ApiError):
        pass
