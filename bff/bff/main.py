"""Pegawai AI BFF: FastAPI app. Run: uv run uvicorn bff.main:app --port 8090 (binds 127.0.0.1)."""
import logging
import asyncio
import json
import time
from typing import Optional
import uuid
from contextlib import asynccontextmanager
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, File, Form, Header, Request, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse, Response, StreamingResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import actions, ai_accounts, apps, artifacts, auth, bot_channels, bots, bridge, cache, config, connections, costs, db, engine, evaluations, group_sync, groups, handover, harden, hermes, http_pool, integrations, kb, master_template, mcp_privileges, memory, memory_blueprint, models_catalog, packages, plan_requests, scheduler, sequences, settings, skill_files, social, stt, subscription, tasks, telegram, tenancy, usage, whatsapp, workspace
from .engine import LIVE, hub
from .errors import ApiError

# httpx logs every request URL at INFO; Telegram's Bot API puts the bot token in the URL path, so keep it out of the journal.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("mcp.server.lowlevel.server").setLevel(logging.WARNING)
logging.getLogger("mcp.server.streamable_http").setLevel(logging.WARNING)


class _McpPingAccessFilter(logging.Filter):
    """Drop routine 200 OK access logs for /mcp (26 Hermes profiles ping every few seconds)."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        return not ('"POST /mcp ' in msg and '" 200' in msg)


logging.getLogger("uvicorn.access").addFilter(_McpPingAccessFilter())


bridge_app = bridge.BridgeApp(bridge.build())  # MCP tools for the Hermes agents at /mcp (see bridge.py)


@asynccontextmanager
async def lifespan(app: FastAPI):
    auth.validate_config()  # no signing secret: fail at startup, never fall back to another key
    bridge.ensure_key()
    await asyncio.to_thread(bridge.ensure_registered)
    await db.open_pool()
    await auth.ensure_admin_password()
    hermes.start_client()
    http_pool.start()
    await engine.recover()
    await groups.recover()
    await sequences.recover()
    await scheduler.recover()
    await kb.recover()
    await bots.adopt_sessions()
    await packages.register_existing_privileges()
    cleaner = asyncio.create_task(db.cleanup_loop())
    sched = asyncio.create_task(scheduler.loop())
    async with bridge_app.mcp.session_manager.run():
        yield
    cleaner.cancel()
    sched.cancel()
    await hermes.stop_client()
    await http_pool.stop()
    await db.close_pool()


app = FastAPI(title="Pegawai AI BFF", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


class _SafeGZipMiddleware:
    """Compress JSON/text responses >= 1 KB, while bypassing SSE streams and MCP so chunks never buffer."""

    def __init__(self, app_asgi, minimum_size: int = 1024):
        self.app_asgi = app_asgi
        self.gzip = GZipMiddleware(app_asgi, minimum_size=minimum_size, compresslevel=5)  # same level as nginx; 9 costs far more CPU

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app_asgi(scope, receive, send)
        path = scope.get("path") or ""
        if path.endswith("/events") or path == "/mcp":
            return await self.app_asgi(scope, receive, send)
        for k, v in scope.get("headers") or ():
            if k == b"accept" and b"text/event-stream" in v:
                return await self.app_asgi(scope, receive, send)
        return await self.gzip(scope, receive, send)


app.add_middleware(_SafeGZipMiddleware, minimum_size=1024)

_current_user_var: ContextVar[str | None] = ContextVar("current_user", default=None)
_current_actor_var: ContextVar[str | None] = ContextVar("current_actor", default=None)
_current_workspace_var: ContextVar[str | None] = ContextVar("current_workspace", default=None)
_current_role_var: ContextVar[str | None] = ContextVar("current_role", default=None)
_current_user_row_var: ContextVar[dict | None] = ContextVar("current_user_row", default=None)
_current_jwt_payload_var: ContextVar[dict | None] = ContextVar("current_jwt_payload", default=None)
_current_auth_header_var: ContextVar[str | None] = ContextVar("current_auth_header", default=None)


@app.middleware("http")
async def auth_context_middleware(request: Request, call_next):
    """Put the token's subject into the request context. Routes decide whether they require it.

    A missing, broken or expired token leaves the context empty; `current_user()` then refuses with 401
    instead of quietly working as the `default` tenant. Routes on `api` verify the session against the
    database through require_user().
    """
    user_id = None
    user_role = None
    payload = None
    raw_auth = request.headers.get("Authorization")
    token = auth.bearer_token(raw_auth)
    if token:
        try:
            payload = auth.decode_token(token)
            user_id = payload.get("sub")
            user_role = payload.get("role")
        except ApiError:
            user_id = None
            user_role = None
            payload = None
    token_reset = _current_actor_var.set(user_id)
    role_reset = _current_role_var.set(user_role)
    row_reset = _current_user_row_var.set(None)
    payload_reset = _current_jwt_payload_var.set(payload)
    auth_reset = _current_auth_header_var.set(raw_auth)
    try:
        response = await call_next(request)
        return response
    finally:
        _current_actor_var.reset(token_reset)
        _current_role_var.reset(role_reset)
        _current_user_row_var.reset(row_reset)
        _current_jwt_payload_var.reset(payload_reset)
        _current_auth_header_var.reset(auth_reset)


@app.exception_handler(ApiError)
async def _api_error(_: Request, e: ApiError):
    return JSONResponse({"error": e.message, **e.extra}, status_code=e.status)


@app.exception_handler(RequestValidationError)
async def _invalid(_: Request, e: RequestValidationError):
    return JSONResponse({"error": "Permintaan tidak valid"}, status_code=400)


@app.exception_handler(StarletteHTTPException)
async def _http(_: Request, e: StarletteHTTPException):
    msg = {404: "Tidak ditemukan", 405: "Metode tidak diizinkan"}.get(e.status_code, "Permintaan gagal")
    return JSONResponse({"error": msg}, status_code=e.status_code)


@app.exception_handler(Exception)
async def _boom(request: Request, e: Exception):
    logging.getLogger("bff").exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse({"error": "Terjadi kesalahan di server"}, status_code=500)


async def require_user(request: Request, authorization: str | None = Header(default=None)) -> str:
    """Every `api` route: a valid, still-active session. Missing/expired/logged-out tokens get 401.

    The request is scoped to the workspace's tenant account (`current_user()`), while `current_actor()` keeps
    the person who signed in: one business shares its AI employees and data, and each conversation keeps its
    author. A member who still has a temporary password may only read /auth/me and set a new password.
    """
    cached_payload = _current_jwt_payload_var.get() if authorization == _current_auth_header_var.get() else None
    user = await auth.authenticate_header(authorization, payload=cached_payload)
    actor = user["id"]
    _current_actor_var.set(actor)
    _current_user_var.set(user.get("tenant_id") or actor)
    _current_workspace_var.set(user.get("workspace_id") or None)
    _current_role_var.set(user.get("role"))
    _current_user_row_var.set(user)
    if user.get("must_change_password") and request.url.path not in PASSWORD_PATHS:
        raise ApiError(403, "Ganti kata sandi sementara Anda dulu sebelum membuka halaman lain.",
                       password_change_required=True)
    return actor


def current_user() -> str:
    """The workspace's tenant id for this request: every tenant table is read and written under it."""
    user_id = _current_user_var.get()
    if not user_id:
        raise ApiError(401, "Silakan login terlebih dahulu untuk membuka halaman ini.")
    return user_id


def current_actor() -> str:
    """The signed-in person of this request (chat authors, chat privacy, member management)."""
    actor = _current_actor_var.get()
    if not actor:
        raise ApiError(401, "Silakan login terlebih dahulu untuk membuka halaman ini.")
    return actor


def current_workspace() -> str | None:
    return _current_workspace_var.get()


def current_role() -> str | None:
    """Role of the authenticated user for this request (populated from DB session by require_user)."""
    return _current_role_var.get()


def is_admin() -> bool:
    """Workspace admin: owner / admin / super_admin. Employees may chat, read results and handle customers only."""
    return workspace.is_admin(current_role())


async def admin_only() -> None:
    """Route dependency for every workspace-changing endpoint: a plain 403 for employees, before any work."""
    workspace.require_admin(current_role())


async def platform_only() -> None:
    """Route dependency for the Pegawai AI team's own tools (quality tests, tool status, customer-service simulator):
    a workspace owner is not the platform team, so the answer is one plain sentence, before any work."""
    await plan_requests.require_platform_admin(current_actor())


def require_admin() -> str:
    """The same rule as `admin_only`, for a handler that passes the checked account onward."""
    workspace.require_admin(current_role())
    return current_user()


PASSWORD_PATHS = ("/api/auth/me", "/api/auth/password", "/api/auth/logout", "/api/bootstrap")


# Public endpoints, by design: health, login, register (403 unless ALLOW_REGISTER), logout (best effort),
# the plan catalog and an invite link's preview/acceptance (a person who has not signed in yet must see them),
# product images (an <img> cannot send an Authorization header; the name is whitelisted), the WhatsApp and
# Telegram webhooks (they check their own verify/secret token), and the Google OAuth callback (the browser
# arrives from Google without our header; the single-use `state` row identifies the user).
public = APIRouter(prefix="/api")
api = APIRouter(prefix="/api", dependencies=[Depends(require_user)])


# ---------- Authentication Endpoints (Sprint 5) ----------

def _client_ip(request: Request) -> str | None:
    """Resolve client IP for rate limiting; trust proxy headers only from local reverse proxy."""
    peer = request.client.host if request.client else None
    if peer in ("127.0.0.1", "::1"):
        real_ip = (request.headers.get("x-real-ip") or "").strip()
        if real_ip:
            return real_ip
        xff = (request.headers.get("x-forwarded-for") or "").split(",", 1)[0].strip()
        if xff:
            return xff
    return peer


@public.post("/auth/login")
async def auth_login(request: Request):
    """Authenticate user with email and password, returning a JWT token and user profile."""
    auth.check_auth_rate(_client_ip(request))
    b = await body_of(request)
    email = b.get("email", "")
    password = b.get("password", "")
    res = await auth.authenticate(email, password)
    return JSONResponse(res)


@public.post("/auth/register")
async def auth_register(request: Request):
    """Create a business workspace from the signup screen: owner account, business name, chosen plan."""
    auth.check_auth_rate(_client_ip(request))
    b = await body_of(request)
    name = b.get("name", "")
    email = b.get("email", "")
    password = b.get("password", "")
    company = b.get("company", "")
    plan_id = b.get("plan_id", "")
    res = await auth.register(name, email, password, company, plan_id)
    return JSONResponse(res)


@api.get("/auth/me")
async def auth_me():
    """Retrieve current authenticated user profile. The token must still be the session in the database."""
    user = await auth.get_user_by_id(current_actor())
    if not user:
        raise ApiError(401, "Sesi Anda sudah berakhir. Silakan login kembali.")
    if user.get("workspace_plan_id"):
        user["plan_id"] = user["workspace_plan_id"]
    return JSONResponse(jsonable_encoder({"ok": True, "user": user}))


@public.post("/auth/password")
async def auth_password(request: Request):
    """Replace your own password. Public route by design: a member with a temporary password can reach nothing
    else, so this is the one thing the forced-change screen may call (the token is still verified here)."""
    user = await auth.authenticate_header(request.headers.get("Authorization"))
    b = await body_of(request)
    return JSONResponse(await auth.change_password(user["id"], b.get("current_password"), b.get("new_password")))


@public.post("/auth/logout")
async def auth_logout(request: Request):
    """End this account's sessions: logout bumps the user's token version, so old tokens stop working."""
    try:
        await auth.revoke_session(request.headers.get("Authorization"))
    except ApiError:
        pass  # an already-invalid token has no session left to revoke; the browser clears its copy anyway
    return JSONResponse({"ok": True, "message": "Berhasil logout"})


async def body_of(request: Request) -> dict:
    try:
        d = await request.json()
    except ValueError:
        raise ApiError(400, "Isi permintaan bukan JSON yang valid")
    if not isinstance(d, dict):
        raise ApiError(400, "Isi permintaan harus berupa objek JSON")
    return d


# ---------- SSE ----------

def _frame(type_: str, data, id_: int) -> str:
    return f"id: {id_}\nevent: {type_}\ndata: {json.dumps(data, default=str, ensure_ascii=False)}\n\n"


def sse_response(gen) -> StreamingResponse:
    return StreamingResponse(gen, media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


async def _pump(key: str | tuple[str, ...], q: asyncio.Queue, first=(), skip=None):
    """Yield SSE frames for a hub queue: retry hint, first frames, live events, keepalive every 15 s.
    `key` may be several hub keys when one queue is subscribed to more than one (the account event stream)."""
    n = 0
    try:
        yield "retry: 3000\n\n"
        for t, d in first:
            n += 1
            yield _frame(t, d, n)
        while True:
            try:
                t, d = await asyncio.wait_for(q.get(), 15)
            except asyncio.TimeoutError:
                yield ": keepalive\n\n"
                continue
            if skip and skip(t, d):
                continue
            n += 1
            yield _frame(t, d, n)
            if t == "done":
                return
    finally:
        for k in (key if isinstance(key, tuple) else (key,)):
            hub.unsubscribe(k, q)


# ---------- health, account ----------

@public.get("/health")
async def health():
    d, h = await asyncio.gather(db.ping(), hermes.alive())
    return {"ok": d and h, "db": d, "hermes": h}


def _features_payload() -> dict:
    return {
        "output": True,
        "pelanggan": True,
        "ai_accounts": True,
        "telegram": True,
        "skill_files": True,
        "social": True,
        "workspace": True,
        # "Hubungi tim Pegawai AI" on a full plan (seats or AI employees): one setting, shown by the app.
        "contact_email": config.CONTACT_EMAIL,
        # Rupiah per US dollar, so the frontend shows one rate everywhere (config.USD_TO_IDR).
        "usd_to_idr": config.USD_TO_IDR,
    }


@api.get("/features")
async def get_features(response: Response):
    """Feature availability flags consumed by the frontend shell (`frontend/src/features.ts`)."""
    # Build capability, not a per-user permission: the same answer for every signed-in account. A short private
    # cache is what K6 allows; the frontend still re-checks on a new tab or login.
    response.headers["Cache-Control"] = "private, max-age=300"
    return _features_payload()


@api.get("/bootstrap")
async def bootstrap():
    """Consolidated initial shell payload: user, features, me, settings, bots, groups, active runs, actions, handover."""
    user = await auth.get_user_by_id(current_actor())
    if not user:
        raise ApiError(401, "Sesi Anda sudah berakhir. Silakan login kembali.")
    if user.get("workspace_plan_id"):
        user["plan_id"] = user["workspace_plan_id"]
    if user.get("must_change_password"):
        return JSONResponse(jsonable_encoder({"ok": True, "user": user, "must_change_password": True}))

    uid = current_user()

    async def _safe_handover():
        try:
            return await handover.list_conversations(uid, state="needs_human", limit=3)
        except ApiError:
            return None

    me_data, settings_data, bots_data, groups_data, runs_data, actions_data, handover_data = await asyncio.gather(
        me(),
        settings.get(uid, current_actor()),
        bots.list_bots(uid),
        groups.list_groups(uid, current_actor(), is_admin()),
        list_runs(status="active", limit=30),
        actions.list_actions(uid, None),
        _safe_handover(),
    )
    return JSONResponse(jsonable_encoder({
        "ok": True,
        "user": user,
        "features": _features_payload(),
        "me": me_data,
        "settings": settings_data,
        "bots": bots_data,
        "groups": groups_data,
        "runs": runs_data,
        "actions": actions_data,
        "handover": handover_data,
    }))


@api.get("/me")
async def me():
    """The workspace's plan, limits and usage, plus who is signed in and what they may change."""
    uid = current_user()
    actor_id = current_actor()
    cached_row = _current_user_row_var.get()
    if cached_row and cached_row.get("id") == actor_id:
        actor = {"id": cached_row["id"], "name": cached_row.get("name"), "email": cached_row.get("email")}
        actor_task = None
    else:
        actor = None
        actor_task = db.q1("select id, name, email from users where id = %s", actor_id)

    async def _counts():
        return await db.q1(
            "select "
            "(select count(*)::int from bots where user_id = %s and deleted_at is null and archived_at is null) as nb, "
            "(select count(*)::int from groups where user_id = %s and deleted_at is null and archived_at is null) as ng, "
            "(select count(*)::int from users where workspace_id = coalesce((select id from workspaces where tenant_user_id = %s), %s) and is_active) as nm",
            uid, uid, uid, uid,
        ) or {"nb": 0, "ng": 0, "nm": 0}

    ws, plan, counts, tokens, act_runs = await asyncio.gather(
        workspace.row_for_tenant(uid),
        engine.get_plan(uid),
        _counts(),
        engine.tokens_month(uid),
        engine.active_runs(uid),
    )
    if actor_task is not None:
        actor = await actor_task

    nb, ng, nm = counts["nb"], counts["ng"], counts["nm"]
    sub_limits = subscription.plan_limits(plan)

    month, storage = await asyncio.gather(
        costs.month(uid, plan["monthly_usd"]),
        subscription.workspace_storage(uid, sub_limits["storage_quota_bytes"]),
    )
    admin = is_admin()
    return {"user": {**(actor or {}), "role": current_role(), "plan_id": plan["id"],
                     "workspace_id": (ws or {}).get("id"), "workspace_name": (ws or {}).get("name") or "",
                     "can_manage": admin, "colorbox": tenancy.is_colorbox(uid),
                     "platform_admin": plan_requests.is_platform_admin((actor or {}).get("email"))},
            "plan": {"id": plan["id"], "name": plan["name"]},
            "limits": {**plan_view(plan), "max_seats": sub_limits["max_seats"],
                       "allowed_model_tiers": sub_limits["allowed_model_tiers"],
                       "storage_quota_bytes": sub_limits["storage_quota_bytes"]},
            "seats": workspace.seats(nm, plan),
            "usage": {"tokens_month": tokens, "bots": nb, "groups": ng,
                      "active_runs": act_runs, "members": nm,
                      "period_end": month["period"]["end"],
                      "credit_percent": subscription.compute_credit_percent(
                          tokens, sub_limits["monthly_tokens"], month.get("percent")),
                      "storage": storage,
                      **{k: month[k] for k in ("cost", "limit", "remaining", "percent", "state", "basis")}}}


@api.get("/subscription/status")
async def get_subscription_status():
    return await subscription.subscription_status(current_user())


def plan_view(plan: dict) -> dict:
    """monthly_usd travels as an exact decimal string, not a float."""
    return {**plan, "monthly_usd": costs.money(plan["monthly_usd"])}


_PLANS_PUBLIC_CACHE = cache.TTLCache(max_entries=4, default_ttl=300.0)


@public.get("/plans")
async def plans(response: Response):
    """The plan cards shown on the signup screen and in the plan dialog; no private data."""
    response.headers["Cache-Control"] = "public, max-age=300"
    hit = _PLANS_PUBLIC_CACHE.get("all")
    if hit is not None:
        return hit
    rows = [{**plan_view(p), "max_seats": subscription.plan_limits(p)["max_seats"]}
            for p in await db.q("select * from plans order by sort")]
    _PLANS_PUBLIC_CACHE.set("all", rows)
    return rows


@api.put("/me/plan", dependencies=[Depends(admin_only)])
async def set_plan(request: Request):
    """A direct switch is the platform team's tool. A business owner asks for a package instead
    (POST /plan/requests), so a normal owner can no longer move the workspace by themselves."""
    await plan_requests.require_platform_admin(
        current_actor(), "Ganti paket langsung hanya untuk tim Pegawai AI. Ajukan paket di Pengaturan > "
                         "Paket & pemakaian, lalu tunggu konfirmasi tim Pegawai AI.")
    pid = (await body_of(request)).get("plan_id")
    if not isinstance(pid, str) or not await db.q1("select 1 as x from plans where id = %s", pid):
        raise ApiError(400, "Paket tidak dikenal")
    ws = await workspace.row_for_tenant(current_user())
    if ws:
        await db.ex("update workspaces set plan_id = %s where id = %s", pid, ws["id"])
    await db.ex("update users set plan_id = %s where id = %s", pid, current_user())
    auth.invalidate_user_cache()
    engine.invalidate_plan(current_user())
    return await me()


# ---------- package requests ("Permintaan paket") ----------
# An owner asks for a package; the platform team answers. The release a downgrade carries is applied only
# on approval (see plan_requests.py).

@api.get("/plan/options", dependencies=[Depends(admin_only)])
async def plan_options():
    """The package cards, what the workspace uses, what may be released, and the last requests."""
    return await plan_requests.options(current_user())


@api.post("/plan/requests", status_code=201, dependencies=[Depends(admin_only)])
async def create_plan_request(request: Request):
    b = await body_of(request)
    return await plan_requests.create(current_user(), current_actor(), b.get("plan_id"), b.get("release"))


@api.post("/plan/requests/{request_id}/cancel", dependencies=[Depends(admin_only)])
async def cancel_plan_request(request_id: str):
    return await plan_requests.cancel(current_user(), current_actor(), request_id)


@api.get("/platform/plan-requests")
async def platform_plan_requests():
    """The platform team's queue. Anyone else gets a 403 before any data is read."""
    return await plan_requests.platform_list(current_actor())


@api.post("/platform/plan-requests/{request_id}/approve")
async def approve_plan_request(request_id: str, request: Request):
    b = await body_of(request)
    return await plan_requests.decide(request_id, current_actor(), True, b.get("note"))


@api.post("/platform/plan-requests/{request_id}/reject")
async def reject_plan_request(request_id: str, request: Request):
    b = await body_of(request)
    return await plan_requests.decide(request_id, current_actor(), False, b.get("note"))


# ---------- archived AI employees, groups and members ("Diarsipkan") ----------

@api.get("/workspace/archive", dependencies=[Depends(admin_only)])
async def workspace_archive():
    return await plan_requests.archived(current_user())


@api.post("/workspace/archive/{kind}/{item_id}/reactivate", dependencies=[Depends(admin_only)])
async def workspace_reactivate(kind: str, item_id: str):
    return await plan_requests.reactivate(current_user(), current_actor(), kind, item_id)


# ---------- workspace members (Pengaturan > Anggota tim) ----------

@api.get("/workspace", dependencies=[Depends(admin_only)])
async def workspace_overview():
    """The business, its members and its seats. Admin-only: employees do not manage people."""
    return await workspace.overview(current_user())


@api.patch("/workspace/members/{member_id}", dependencies=[Depends(admin_only)])
async def workspace_set_member(member_id: str, request: Request):
    """Deactivate or reactivate a member. Deactivating ends their sessions at once (token_version)."""
    is_active = (await body_of(request)).get("is_active")
    if not isinstance(is_active, bool):
        raise ApiError(400, "Status anggota harus aktif atau tidak aktif")
    return await workspace.set_member_active(current_user(), member_id, is_active, current_actor())


# ---------- invite links (Undang anggota; Pengaturan > Anggota tim) ----------

@api.get("/workspace/invites", dependencies=[Depends(admin_only)])
async def workspace_invites():
    """Every invite of this workspace: waiting, joined, expired or cancelled."""
    return await workspace.list_invites(current_user())


@api.post("/workspace/invites", status_code=201, dependencies=[Depends(admin_only)])
async def workspace_create_invite(request: Request):
    """Create a one-use invite link. The token is returned once; the database keeps only its hash."""
    b = await body_of(request)
    return await workspace.create_invite(current_user(), b.get("email"), b.get("role") or "member", current_actor())


@api.post("/workspace/invites/{invite_id}/cancel", dependencies=[Depends(admin_only)])
async def workspace_cancel_invite(invite_id: str):
    """Cancel a pending invite; its link stops working at once."""
    return await workspace.cancel_invite(current_user(), invite_id, current_actor())


@public.get("/invites/{token}")
async def invite_preview(token: str):
    """What the join page shows before signing in: the business, the role, and whether the link still works."""
    return await workspace.invite_by_token(token)


@public.post("/invites/{token}")
async def invite_accept(token: str, request: Request):
    """Join from an invite link: create the invited account, then return its session token."""
    b = await body_of(request)
    return await workspace.accept_invite(token, b.get("name"), b.get("password"))


# ---------- bots ----------

@api.get("/templates")
async def templates():
    return await bots.templates(current_user())


@api.get("/business-profile")
async def get_business_profile():
    return await packages.business_profile(current_user())


@api.put("/business-profile")
async def put_business_profile(request: Request):
    b = await body_of(request)
    return await packages.save_business_profile(current_user(), b.get("values"), current_role())


@api.get("/bots")
async def list_bots():
    return await bots.list_bots(current_user())


@api.post("/bots", status_code=201, dependencies=[Depends(admin_only)])
async def create_bot(request: Request):
    return await bots.create_bot(require_admin(), await body_of(request))


@api.get("/bots/{bot_id}")
async def get_bot(bot_id: str):
    return await bots.get_bot_view(current_user(), bot_id)


@api.patch("/bots/{bot_id}", dependencies=[Depends(admin_only)])
async def update_bot(bot_id: str, request: Request):
    return await bots.update_bot(require_admin(), bot_id, await body_of(request))


_ORIG_HERMES_CALL = hermes.call
_TOOLS_CACHE = cache.TTLCache(max_entries=128, default_ttl=60.0)


@api.get("/tools", dependencies=[Depends(platform_only)])
async def tools(bot: str | None = None, fresh: int = 0):
    """Toolsets each bot's Hermes API serves right now (GET /p/<bot>/v1/toolsets). A bot that does not answer is ok=false."""
    uid = current_user()
    cache_key = (uid, bot)
    if not fresh and hermes.call is _ORIG_HERMES_CALL:
        hit = _TOOLS_CACHE.get(cache_key)
        if hit is not None:
            return hit

    async def one(b: dict) -> dict:
        try:
            r = await hermes.call(b["id"], "GET", "/v1/toolsets", timeout=8)
            data = r.json()["data"] if r.status_code == 200 else None
            if not isinstance(data, list):
                raise ValueError
            ts = [{"name": t["name"], "label": t.get("label") or t["name"], "description": t.get("description") or "",
                   "tools": t.get("tools") or [], "enabled": t.get("enabled") is True} for t in data]
            return {"bot_id": b["id"], "name": b["name"], "ok": True, "toolsets": ts}
        except (ApiError, ValueError, KeyError, TypeError):
            return {"bot_id": b["id"], "name": b["name"], "ok": False, "toolsets": []}
    rows = await bots.list_bots(uid)
    if bot:
        rows = [b for b in rows if b["id"] == bot]
        if not rows:
            raise ApiError(404, "Bot tidak ditemukan")
    out = {"deny": sorted(harden.DENY), "bots": await asyncio.gather(*(one(b) for b in rows))}
    if hermes.call is _ORIG_HERMES_CALL:
        _TOOLS_CACHE.set(cache_key, out)
    return out


# ---- Aplikasi: Hermes connector catalog and per-agent skills (apps.py) ----
@api.get("/apps/catalog")
async def apps_catalog(fresh: int = 0):
    # No browser caching: right after connecting an app the page reads this again and must see it connected.
    return {"categories": [{"id": i, "name": n} for i, n in apps.CATEGORIES], "apps": await apps.catalog(bool(fresh))}


@api.post("/apps/{app_id}/connect", dependencies=[Depends(admin_only)])
async def apps_connect(app_id: str):
    return await apps.connect(app_id)


@api.get("/apps/{app_id}/status")
async def apps_status(app_id: str):
    return await apps.status(app_id)


@api.post("/apps/{app_id}/disconnect", status_code=204, dependencies=[Depends(admin_only)])
async def apps_disconnect(app_id: str):
    await apps.disconnect(app_id)


@api.get("/skills")
async def skills_all():
    return await apps.all_skills(current_user())


@api.get("/agents/{slug}/skills")
async def agent_skills(slug: str):
    return {"skills": await apps.agent_skills(current_user(), slug)}


@api.put("/agents/{slug}/skills", dependencies=[Depends(admin_only)])
async def agent_skill_set(slug: str, request: Request):
    b = await body_of(request)
    return {"skills": await apps.set_skill(require_admin(), slug, b.get("name"), b.get("enabled") is True)}


# ---- R5: Custom SKILL.md files per agent (Hermes profile skills/<cat>/<name>/SKILL.md) ----

@api.get("/agents/{slug}/skill-files")
async def agent_skill_files_list(slug: str):
    return await skill_files.list_skill_files(current_user(), slug, role=current_role())


@api.get("/agents/{slug}/skill-files/{name}")
async def agent_skill_file_get(slug: str, name: str):
    return await skill_files.get_skill_file(current_user(), slug, name)


@api.post("/agents/{slug}/skill-files", status_code=201, dependencies=[Depends(admin_only)])
async def agent_skill_file_create(slug: str, request: Request):
    ctype = (request.headers.get("content-type") or "").lower()
    if ctype.startswith("multipart/form-data"):
        form = await request.form()
        up = form.get("file")
        if up is None or not hasattr(up, "read"):
            raise ApiError(422, "Berkas SKILL.md wajib diunggah.")
        fname = (getattr(up, "filename", None) or "").lower()
        if fname and not fname.endswith((".md", ".txt")):
            raise ApiError(422, "Hanya berkas teks .md yang diizinkan pada versi ini.")
        raw = await up.read(skill_files.MAX_FILE_BYTES + 1)
        if len(raw) > skill_files.MAX_FILE_BYTES:
            raise ApiError(422, "Ukuran berkas skill melebihi batas maksimal 64 KB.")
        cat = form.get("category")
        body = {"category": str(cat) if cat is not None else None, "content": raw}
    else:
        body = await body_of(request)
    return await skill_files.create_skill_file(current_user(), slug, body, role=current_role())


@api.put("/agents/{slug}/skill-files/{name}", dependencies=[Depends(admin_only)])
async def agent_skill_file_update(slug: str, name: str, request: Request):
    return await skill_files.update_skill_file(current_user(), slug, name, await body_of(request), role=current_role())


@api.put("/agents/{slug}/skill-files/{name}/enabled", dependencies=[Depends(admin_only)])
async def agent_skill_file_toggle(slug: str, name: str, request: Request):
    b = await body_of(request)
    return await skill_files.set_skill_enabled(current_user(), slug, name, b.get("enabled"), role=current_role())


@api.delete("/agents/{slug}/skill-files/{name}", status_code=204, dependencies=[Depends(admin_only)])
async def agent_skill_file_delete(slug: str, name: str):
    await skill_files.delete_skill_file(current_user(), slug, name, role=current_role())


@api.post("/agents/{slug}/skill-files/{name}/restore", dependencies=[Depends(admin_only)])
async def agent_skill_file_restore(slug: str, name: str, request: Request):
    b = await body_of(request)
    return await skill_files.restore_skill_version(current_user(), slug, name, b.get("version_id", ""), role=current_role())


@api.get("/agents/{slug}/telegram")
async def agent_telegram_status(slug: str):
    return await bot_channels.get_status(current_user(), slug)


@api.post("/agents/{slug}/telegram/start", dependencies=[Depends(admin_only)])
async def agent_telegram_start(slug: str):
    return await bot_channels.start_pairing(current_user(), slug, role=current_role())


@api.post("/agents/{slug}/telegram/token", dependencies=[Depends(admin_only)])
async def agent_telegram_token(slug: str, request: Request):
    return await bot_channels.connect_manual_token(current_user(), slug, await body_of(request), role=current_role())


@api.put("/agents/{slug}/telegram/allowed", dependencies=[Depends(admin_only)])
async def agent_telegram_allowed(slug: str, request: Request):
    return await bot_channels.set_allowed_users(current_user(), slug, await body_of(request), role=current_role())


@api.delete("/agents/{slug}/telegram", status_code=204, dependencies=[Depends(admin_only)])
async def agent_telegram_delete(slug: str):
    await bot_channels.disconnect(current_user(), slug, role=current_role())


@api.delete("/bots/{bot_id}", status_code=204, dependencies=[Depends(admin_only)])
async def delete_bot(bot_id: str):
    await bots.delete_bot(require_admin(), bot_id)


async def _owned_session(bot_id: str, sid: str) -> None:
    """A conversation of this workspace. Employees only reach conversations they started themselves; the owner and
    admins read every conversation of the business (the chat screen tells employees so)."""
    await bots.get_bot(current_user(), bot_id)
    if is_admin():
        found = await db.q1("select 1 as x from chat_sessions where session_id = %s and user_id = %s and bot_id = %s",
                            sid, current_user(), bot_id)
    else:
        found = await db.q1("select 1 as x from chat_sessions where session_id = %s and user_id = %s and bot_id = %s "
                            "and created_by = %s", sid, current_user(), bot_id, current_actor())
    if not found:
        raise ApiError(404, "Sesi tidak ditemukan")


def _passthrough(r) -> JSONResponse:
    try:
        content = r.json()
    except ValueError:
        content = {}
    if r.status_code >= 400:
        return JSONResponse({"error": "Mesin agen menolak permintaan"}, status_code=502 if r.status_code >= 500 else r.status_code)
    return JSONResponse(content, status_code=r.status_code)


@api.get("/bots/{bot_id}/sessions")
async def bot_sessions(bot_id: str, limit: int = 200, offset: int = 0, sid: Optional[str] = None):
    """Conversations, newest first. `next` is the offset of the following page (null at the end). `sid`: the conversation on
    screen, added when it is older than this page. Hermes pages before we drop what this person may not see (other people's
    and group sessions), so a thin page is topped up from the next ones."""
    await bots.get_bot(current_user(), bot_id)
    limit, at = min(max(limit, 1), 200), max(offset, 0)
    rows: dict[str, dict] = {}

    async def keep(data: list[dict]) -> None:
        if is_admin():  # only the owner's browsing claims not-yet-registered Hermes sessions for the workspace
            await bots.adopt_bot_sessions(current_user(), bot_id, data)
        ids = [s["id"] for s in data if isinstance(s.get("id"), str) and not s["id"].startswith("grup-")]
        if not ids:
            return
        if is_admin():  # the owner reads the whole workspace's history
            found = await db.q("select session_id from chat_sessions where user_id = %s and bot_id = %s and session_id = any(%s)",
                               current_user(), bot_id, ids)
        else:  # each person sees their own conversations
            found = await db.q("select session_id from chat_sessions where user_id = %s and bot_id = %s and created_by = %s "
                               "and session_id = any(%s)", current_user(), bot_id, current_actor(), ids)
        owned = {r["session_id"] for r in found} & set(ids)
        rows.update({s["id"]: s for s in data if s.get("id") in owned})

    for _ in range(10):  # a bound, not a target: `next` lets the reader go on
        r = await hermes.call(bot_id, "GET", f"/api/sessions?limit={limit}&offset={at}")
        if r.status_code != 200:
            raise ApiError(502, "Gagal mengambil riwayat chat")
        page = r.json()
        await keep(page.get("data", []))
        at = at + limit if page.get("has_more") else None
        if at is None or len(rows) * 2 >= limit:
            break
    if sid and sid not in rows and at is not None:
        r = await hermes.call(bot_id, "GET", f"/api/sessions/{quote(sid, safe='')}")
        if r.status_code == 200 and isinstance(r.json().get("session"), dict):
            await keep([r.json()["session"]])
    data = sorted(rows.values(), key=lambda s: s.get("last_active") or s.get("started_at") or 0, reverse=True)
    return {"object": "list", "data": data, "next": at}


@api.get("/bots/{bot_id}/sessions/{sid}/messages")
async def session_messages(bot_id: str, sid: str, limit: int = 60, before: Optional[str] = None):
    """The newest stored rows, or the ones before cursor `before` (`pagination.next_cursor` of the previous answer). Tool results
    are cut short: the chat only shows which tool ran."""
    await _owned_session(bot_id, sid)
    path = f"/api/sessions/{sid}/messages?order=latest&limit={min(max(limit, 1), 500)}&tool_preview_chars=200"
    return _passthrough(await hermes.call(bot_id, "GET", path + (f"&before_cursor={quote(before, safe='')}" if before else "")))


@api.patch("/bots/{bot_id}/sessions/{sid}")
async def rename_session(bot_id: str, sid: str, request: Request):
    await _owned_session(bot_id, sid)
    b = await body_of(request)
    title = b.get("title")
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 120:
        raise ApiError(400, "Judul wajib diisi (maksimal 120 karakter)")
    return _passthrough(await hermes.call(bot_id, "PATCH", f"/api/sessions/{sid}", json_body={"title": title.strip()}))


@api.delete("/bots/{bot_id}/sessions/{sid}", status_code=204)
async def delete_session(bot_id: str, sid: str):
    await _owned_session(bot_id, sid)
    r = await hermes.call(bot_id, "DELETE", f"/api/sessions/{sid}")
    if r.status_code >= 400 and r.status_code != 404:
        raise ApiError(502, "Gagal menghapus sesi")
    await db.ex("delete from chat_sessions where session_id = %s", sid)


# ---- Ingatan: what one agent remembers long-term (Hermes MEMORY.md / USER.md) ----
# File I/O and Hermes' lock live in memory.py; every route first proves the caller owns the bot.

@api.get("/bots/{bot_id}/memory")
async def bot_memory(bot_id: str):
    await bots.get_bot(current_user(), bot_id)
    return await asyncio.to_thread(memory.snapshot, bot_id)


@api.delete("/bots/{bot_id}/memory/{item_id}", status_code=204, dependencies=[Depends(admin_only)])
async def delete_memory_item(bot_id: str, item_id: str):
    await bots.get_bot(current_user(), bot_id)
    await asyncio.to_thread(memory.delete_item, bot_id, item_id)


@api.delete("/bots/{bot_id}/memory", status_code=204, dependencies=[Depends(admin_only)])
async def clear_bot_memory(bot_id: str, request: Request, confirm: bool = False):
    await bots.get_bot(current_user(), bot_id)
    if not confirm:
        try:
            body = await request.json()
        except ValueError:
            body = {}
        confirm = isinstance(body, dict) and body.get("confirm") is True
    if not confirm:
        raise ApiError(400, "Konfirmasi diperlukan untuk menghapus semua ingatan")
    await asyncio.to_thread(memory.clear_all, bot_id)


# ---------- runs ----------

@api.post("/bots/{bot_id}/runs", status_code=202)
async def create_run(bot_id: str, request: Request):
    uid = current_user()
    bot = await bots.get_bot(uid, bot_id)
    b = await body_of(request)
    text, sid = b.get("input"), b.get("session_id")
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 20000:
        raise ApiError(400, "Pesan wajib diisi (maksimal 20000 karakter)")
    kb_ids = await kb.owned_ids(uid, b.get("kb_items"))
    if sid is not None:
        await _owned_session(bot_id, str(sid))
    else:
        sid = f"web-{uuid.uuid4().hex[:12]}"
        await db.ex("insert into chat_sessions (session_id, user_id, bot_id, created_by) values (%s, %s, %s, %s)",
                    sid, uid, bot_id, current_actor())
    ins = b.get("instructions")  # optional per-run instructions (the frontend's experimental structured mode)
    if ins is not None and (not isinstance(ins, str) or len(ins) > 6000):
        raise ApiError(400, "Instruksi harus berupa teks (maksimal 6000 karakter)")
    ins = ins.strip() if isinstance(ins, str) and ins.strip() else None
    workflow, stage, test_mode = b.get("workflow"), b.get("stage"), b.get("test_mode", False)
    if workflow not in (None, "cs", "marketing"):
        raise ApiError(400, "Workflow harus cs atau marketing")
    if stage is not None and (not isinstance(stage, str) or not 1 <= len(stage.strip()) <= 60):
        raise ApiError(400, "Stage harus berupa teks (maksimal 60 karakter)")
    if not isinstance(test_mode, bool):
        raise ApiError(400, "test_mode harus true atau false")
    origin = engine.clean_origin(b.get("origin")) or engine.infer_origin(None, workflow)
    run, saved = await engine.chat_turn(uid, bot, sid, text.strip(), instructions=ins, workflow=workflow,
                                        stage=stage, test_mode=test_mode, kb_ids=kb_ids, origin=origin)
    return {"run": engine.run_view(run), "session_id": sid, "kb": saved}


@api.get("/runs")
async def list_runs(status: str = "recent", limit: int = 30, bot: str | None = None):
    limit = max(1, min(limit, 100))
    cond = "r.status = any(%s)" if status == "active" else "not (r.status = any(%s))"
    rows = await db.q(f"select r.id, r.bot_id, b.name as bot_name, r.kind, r.status, left(r.input, 120) as input, "
                      f"r.group_id, r.session_id, r.total_tokens, r.created_at, r.finished_at, r.meta->'origin' as origin, r.meta->>'workflow' as wf "
                      f"from runs r join bots b on b.id = r.bot_id where r.user_id = %s and {cond} "
                      f"and (%s::text is null or r.bot_id = %s) order by r.created_at desc limit %s",
                      current_user(), list(engine.ACTIVE), bot, bot, limit)
    for r in rows:  # runs from before origin existed: infer it
        r["origin"] = r["origin"] or engine.infer_origin(r["group_id"], r["wf"])
        del r["wf"]
    return rows


async def _owned_run(rid: str) -> dict:
    try:
        uuid.UUID(rid)
    except ValueError:
        raise ApiError(404, "Tugas tidak ditemukan")
    row = await db.q1("select * from runs where id = %s and user_id = %s", rid, current_user())
    if not row:
        raise ApiError(404, "Tugas tidak ditemukan")
    return row


async def _run_events(rid: str) -> list[dict]:
    return await db.q("select seq, type, payload, created_at from run_events where run_id = %s "
                      "and (type like 'tool.%%' or type like 'approval.%%') order by seq, id", rid)


def _stream_artifact_response(
    row: dict,
    path: Path,
    request: Request,
    *,
    force_download: bool = False,
    cache_control: str = "private, max-age=3600",
) -> Response:
    """Serve an artifact file with nosniff headers, safe Content-Disposition, and HTTP Range playback support."""
    size = path.stat().st_size
    mime = row["mime"]
    name = row["name"]
    disp_type = "attachment" if (force_download or mime not in artifacts.INLINE_SAFE_MIMES) else "inline"
    headers = {
        "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f"{disp_type}; filename*=UTF-8''{quote(name)}",
        "Accept-Ranges": "bytes",
        "Cache-Control": cache_control,
    }
    try:
        byte_range = artifacts.parse_byte_range(request.headers.get("range"), size)
    except ValueError:
        return Response(
            status_code=416,
            headers={
                "Content-Range": f"bytes */{size}",
                "Accept-Ranges": "bytes",
                "X-Content-Type-Options": "nosniff",
            },
        )
    if byte_range is not None:
        start, end = byte_range
        length = end - start + 1
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        headers["Content-Length"] = str(length)

        async def _partial():
            with path.open("rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = await asyncio.to_thread(f.read, min(65536, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk

        return StreamingResponse(_partial(), status_code=206, media_type=mime, headers=headers)

    headers["Content-Length"] = str(size)

    async def _full():
        with path.open("rb") as f:
            while True:
                chunk = await asyncio.to_thread(f.read, 65536)
                if not chunk:
                    break
                yield chunk

    return StreamingResponse(_full(), status_code=200, media_type=mime, headers=headers)


@api.get("/artifacts")
async def list_artifacts(
    bot_id: Optional[str] = None,
    session_id: Optional[str] = None,
    type: Optional[str] = None,
    before: Optional[str] = None,
    limit: int = 24,
):
    return await artifacts.list_artifacts(
        current_user(),
        bot_id=bot_id,
        session_id=session_id,
        kind=type,
        before=before,
        limit=limit,
    )


@api.get("/artifacts/{aid}")
async def get_artifact(aid: str, request: Request, download: bool = False):
    row, path = await artifacts.get_owned_artifact(aid, current_user())
    return _stream_artifact_response(row, path, request, force_download=download, cache_control="private, max-age=3600")


@api.post("/artifacts/{aid}/link")
async def link_artifact(aid: str):
    return await artifacts.mint_stream_link(aid, current_user())


@api.post("/stt/transcribe")
async def transcribe_voice(
    file: UploadFile = File(...),
    language: str = Form(""),
):
    data = await file.read()
    return await stt.transcribe_audio(
        data,
        content_type=file.content_type,
        filename=file.filename,
        language=language,
    )


@public.get("/artifacts/{aid}/stream")
async def stream_artifact_signed(aid: str, request: Request, exp: int = 0, sig: str = ""):
    row, path = await artifacts.verify_stream_link(aid, exp, sig)
    return _stream_artifact_response(row, path, request, force_download=False, cache_control="private, max-age=60")


@public.get("/public/artifacts/{token}")
async def get_public_artifact(token: str, request: Request):
    row, path = await artifacts.get_public_artifact(token)
    return _stream_artifact_response(row, path, request, force_download=False, cache_control="public, max-age=300")


@api.get("/runs/{rid}")
async def get_run(rid: str):
    row = await _owned_run(rid)
    atts = await artifacts.list_for_run(rid, current_user())
    if not atts:
        atts = list((row.get("meta") or {}).get("attachments") or [])
    return {**engine.run_view(row), "events": await _run_events(rid), "attachments": atts}


@api.get("/runs/{rid}/stream")
async def run_stream(rid: str):
    await _owned_run(rid)
    q = hub.subscribe(rid)  # subscribe first so nothing is lost between the snapshot and the live part
    try:
        row = await _owned_run(rid)
        lv = LIVE.get(rid)
        out = "".join(lv.out) if lv else row["output"]
        snap = {"output": out, "status": row["status"], "events": await _run_events(rid),
                "reasoning": "\n\n".join(lv.steps) if lv else row["reasoning"] or "",
                "clarify": lv.clarify if lv else None}
        first = [("snapshot", snap)]
        if row["status"] not in engine.ACTIVE:
            first.append(("done", {"status": row["status"], "output": row["output"], "reasoning": row["reasoning"],
                                   "error": row["error"], "usage": {"input_tokens": row["input_tokens"],
                                                                    "output_tokens": row["output_tokens"],
                                                                    "total_tokens": row["total_tokens"]},
                                   **engine.done_extra(row["meta"])}))
            hub.unsubscribe(rid, q)
            return sse_response(_one_shot(first))
    except BaseException:
        hub.unsubscribe(rid, q)
        raise
    # deltas already inside the snapshot are skipped by their end offset
    return sse_response(_pump(rid, q, first, skip=lambda t, d: t == "delta" and d.get("end", 0) <= len(out)))


async def _one_shot(first):
    yield "retry: 3000\n\n"
    for i, (t, d) in enumerate(first, 1):
        yield _frame(t, d, i)


@api.post("/runs/{rid}/stop")
async def stop_run(rid: str):
    return await engine.stop(current_user(), rid)


@api.post("/runs/{rid}/steer")
async def steer_run(rid: str, request: Request):
    text = (await body_of(request)).get("text")
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 4000:
        raise ApiError(400, "Pesan wajib diisi (maksimal 4000 karakter)")
    return await engine.steer(current_user(), rid, text.strip())


@api.post("/runs/{rid}/approval")
async def approve_run(rid: str, request: Request):
    return await engine.approval(current_user(), rid, (await body_of(request)).get("choice"))


@api.post("/runs/{rid}/clarify")
async def clarify_run(rid: str, request: Request):
    return await engine.clarify(current_user(), rid, (await body_of(request)).get("answer"))


# ---------- settings ----------

@api.get("/models")
async def models(bot: str | None = None, bot_id: str | None = None):
    data = await settings.catalog(current_user(), bot_id=bot or bot_id)
    return {**data, **await models_catalog.decorate(current_user(), data["providers"], data.get("install_default"))}


@api.get("/model/options")
async def model_options(bot: str | None = None, bot_id: str | None = None):
    data = await settings.catalog(current_user(), bot_id=bot or bot_id)
    return {**data, **await models_catalog.decorate(current_user(), data["providers"], data.get("install_default"))}


# ---------- R4: User-Owned AI Accounts ----------

@api.get("/ai-accounts")
async def ai_accounts_list():
    return await ai_accounts.list_accounts(current_user())


@api.get("/ai-accounts/openrouter/start")
async def ai_accounts_openrouter_start():
    return await ai_accounts.start_openrouter_oauth(current_user())


@public.get("/ai-accounts/openrouter/callback")
async def ai_accounts_openrouter_callback(request: Request):
    return RedirectResponse(await ai_accounts.openrouter_callback(dict(request.query_params)), status_code=303)


@api.post("/ai-accounts/{provider}", dependencies=[Depends(admin_only)])
async def ai_accounts_connect(provider: str, request: Request):
    return await ai_accounts.save_api_key(current_user(), provider, await body_of(request))


@api.post("/ai-accounts/{provider}/test")
async def ai_accounts_test(provider: str):
    return await ai_accounts.test_account(current_user(), provider)


@api.delete("/ai-accounts/{provider}", status_code=204, dependencies=[Depends(admin_only)])
async def ai_accounts_delete(provider: str):
    await ai_accounts.disconnect_account(current_user(), provider)


@api.get("/settings")
async def get_settings():
    return await settings.get(current_user(), current_actor())


@api.patch("/settings")
async def patch_settings(request: Request):
    return await settings.patch(current_user(), await body_of(request), current_actor(), is_admin())


@api.get("/settings/knowledge")
async def settings_knowledge():
    return {"retention_days": settings.RETENTION_DAYS}


# ---------- knowledge base (the user's own files and links) ----------

@api.get("/kb/items")
async def kb_items():
    return await kb.list_items(current_user())


@api.post("/kb/files", status_code=201, dependencies=[Depends(admin_only)])
async def kb_upload(request: Request, file: UploadFile = File(...)):
    if int(request.headers.get("content-length") or 0) > kb.MAX_FILE_BYTES + 1024 * 1024:  # before reading the whole body
        raise ApiError(413, f"Berkas terlalu besar (maksimal {kb.MAX_FILE_BYTES // (1024 * 1024)} MB).")
    data = await file.read(kb.MAX_FILE_BYTES + 1)
    return await kb.ingest_file(current_user(), file.filename or "", data)


@api.post("/kb/links", status_code=201, dependencies=[Depends(admin_only)])
async def kb_add_link(request: Request):
    url = (await body_of(request)).get("url")
    if not isinstance(url, str):
        raise ApiError(400, "Alamat web wajib diisi")
    return await kb.ingest_url(current_user(), url.strip())


@api.delete("/kb/items/{item_id}", status_code=204, dependencies=[Depends(admin_only)])
async def kb_delete(item_id: str):
    await kb.delete_item(current_user(), item_id)


@api.get("/kb/{item_id}/file")
async def kb_file(item_id: str):
    name, mime, data = await kb.get_file(current_user(), item_id)
    disp = "attachment" if mime.endswith("wordprocessingml.document") else "inline"  # Word cannot be shown by a browser
    return Response(data, media_type=mime, headers={
        "Content-Disposition": f"{disp}; filename*=UTF-8''{quote(name, safe='')}",
        "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


@api.get("/kb/{item_id}/text")
async def kb_text(item_id: str):
    return await kb.get_text(current_user(), item_id)


@api.post("/kb/items/{item_id}/refresh", dependencies=[Depends(admin_only)])
async def kb_refresh(item_id: str):
    return await integrations.refresh_item(current_user(), item_id)


@api.get("/kb/matrix")
async def kb_access_matrix():
    """Retrieve the per-agent KB privilege and access matrix."""
    return kb.get_kb_access_matrix()


@api.get("/kb/access-check")
async def kb_access_check(bot_id: str, item_id: str | None = None, category: str | None = None):
    """Verify if a specific agent has permission to access a KB item or category."""
    cat = category
    item_name = ""
    if item_id and not cat:
        item = await db.q1("select * from kb_items where id = %s and user_id = %s", kb._own_id(item_id), current_user())
        if not item:
            raise ApiError(404, "Item tidak ditemukan")
        cat = item.get("category", "general")
        item_name = item.get("name", "")
    
    cat = cat or "general"
    allowed = kb.can_agent_access_item(bot_id, cat, item_name, await kb.agent_categories(bot_id))
    reason = (
        f"Agen '{bot_id}' diizinkan mengakses dokumen kategori '{cat}'."
        if allowed else
        f"Akses ditolak: Agen '{bot_id}' tidak memiliki izin mengakses dokumen kategori '{cat}'. Dokumen Finance/Keuangan terisolasi."
    )
    return {
        "bot_id": bot_id,
        "category": cat,
        "item_id": item_id,
        "item_name": item_name,
        "allowed": allowed,
        "reason": reason
    }


@api.post("/kb/items/{item_id}/category", dependencies=[Depends(admin_only)])
async def kb_update_category(item_id: str, request: Request):
    """Categorize a KB item (general, finance, cs, marketing, catalog, hr, legal)."""
    body = await body_of(request)
    category = body.get("category")
    if not category or category not in ("general", "finance", "cs", "marketing", "catalog", "hr", "legal"):
        raise ApiError(400, "Kategori tidak valid (pilih: general, finance, cs, marketing, catalog, hr, legal)")
    
    updated = await db.q1(
        "update kb_items set category = %s where id = %s and user_id = %s returning *",
        category, kb._own_id(item_id), current_user()
    )
    if not updated:
        raise ApiError(404, "Item tidak ditemukan")
    return kb.view(updated)


# ---------- mcp multi-account privileges ----------

@api.get("/mcp/privileges")
async def mcp_privileges_list():
    """List configured MCP accounts, privilege tiers (Read/Write/Admin), and tool classifications."""
    return mcp_privileges.list_mcp_privileges()


@api.post("/mcp/verify")
async def mcp_verify_privilege(request: Request):
    """Verify whether a bot/account can call an MCP tool without executing it."""
    body = await body_of(request)
    bot_id = body.get("bot_id", "default")
    tool_name = body.get("tool_name")
    account_id = body.get("account_id")
    if not tool_name:
        raise ApiError(400, "tool_name wajib diisi")
    
    allowed, reason = mcp_privileges.check_mcp_privilege(bot_id, tool_name, account_id)
    return {
        "bot_id": bot_id,
        "tool_name": tool_name,
        "account_id": account_id,
        "allowed": allowed,
        "required_privilege": mcp_privileges.TOOL_PRIVILEGES.get(tool_name, "write"),
        "agent_privilege": mcp_privileges.get_agent_privilege(bot_id).value,
        "reason": reason
    }


# ---------- connections (Google Drive, Gmail) ----------

@api.get("/connections")
async def connections_list(fresh: bool = False):
    return await integrations.list_checked(current_user(), fresh)


@api.get("/connections/notion/status")
async def notion_connection_status():
    return await apps.status("notion")


@api.post("/connections/notion/start", dependencies=[Depends(admin_only)])
async def notion_connection_start():
    return await apps.connect("notion")


@api.post("/connections/{provider}/start", dependencies=[Depends(admin_only)])
async def connections_start(provider: str):
    return await connections.start(current_user(), provider)


@public.get("/connections/{family}/callback")
async def connections_callback(family: str, request: Request):
    """OAuth providers send the browser here without our session header; the single-use state row names the user."""
    if family not in {"google", "instagram", "canva", "tiktok"}:
        raise ApiError(404, "Tidak ditemukan")
    return RedirectResponse(await connections.callback(None, family, dict(request.query_params)), status_code=303)


@api.get("/social/posts")
async def social_posts_list(platform: str = "instagram", limit: int = 20):
    return await social.list_posts(current_user(), platform=platform, limit=limit)


# ---------- Pelanggan / Human Handover (K3) ----------

@api.get("/conversations")
async def conversations_list(
    channel: str = "whatsapp",
    state: Optional[str] = None,
    bot_id: Optional[str] = None,
    before: Optional[str] = None,
    limit: int = 30,
):
    return await handover.list_conversations(current_user(), state=state, bot_id=bot_id, before=before, limit=limit)


@api.get("/conversations/{cid}")
async def conversation_get(cid: str):
    return await handover.get_conversation(current_user(), cid)


@api.get("/conversations/{cid}/messages")
async def conversation_messages(cid: str, before: Optional[str] = None, limit: int = 50):
    return await handover.list_messages(current_user(), cid, before=before, limit=limit)


@api.post("/conversations/{cid}/takeover")
async def conversation_takeover(cid: str):
    """A person (admin or employee) takes over a customer chat: the customer is told the staff member's name."""
    u = await db.q1("select name from users where id = %s", current_actor())
    return await handover.takeover(current_user(), cid, staff_name=(u or {}).get("name") or "Staf")


@api.post("/conversations/{cid}/return")
async def conversation_return(cid: str):
    return await handover.hand_back(current_user(), cid)


@api.delete("/connections/{provider}", status_code=204, dependencies=[Depends(admin_only)])
async def connections_disconnect(provider: str):
    await connections.disconnect(current_user(), provider)


@api.get("/connections/gdrive/files")
async def drive_files(q: str = "", page: str | None = None):
    return await integrations.drive_list(current_user(), q, page)


@api.post("/connections/gdrive/import", dependencies=[Depends(admin_only)])
async def drive_import(request: Request):
    return {"items": await integrations.drive_import(current_user(), (await body_of(request)).get("ids"))}


@api.post("/connections/gmail/draft", status_code=201, dependencies=[Depends(admin_only)])
async def gmail_draft(request: Request):
    b = await body_of(request)
    return await integrations.gmail_draft(current_user(), b.get("to"), b.get("subject"), b.get("body"))


@api.get("/tools/integrations", dependencies=[Depends(platform_only)])
async def tools_integrations():
    """Unified status overview of all third-party tool integrations (Google Drive, Gmail, Notion, WhatsApp)."""
    try:
        conns = await integrations.list_checked(current_user(), False)
    except Exception:
        conns = []
    conn_map = {c["provider"]: c for c in conns}
    try:
        notion_status = await asyncio.wait_for(apps.status("notion"), timeout=4.0)
    except Exception:
        notion_status = {"status": "not_connected", "waiting": False}
    wa_status = await whatsapp.get_status()
    return {
        "tools": [
            {
                "id": "gdrive",
                "name": "Google Drive",
                "category": "docs",
                "type": "oauth",
                "configured": conn_map.get("gdrive", {}).get("configured", False),
                "status": conn_map.get("gdrive", {}).get("status", "disconnected"),
                "account": conn_map.get("gdrive", {}).get("account"),
                "redirect_uri": conn_map.get("gdrive", {}).get("redirect_uri")
            },
            {
                "id": "gmail",
                "name": "Gmail",
                "category": "comms",
                "type": "oauth",
                "configured": conn_map.get("gmail", {}).get("configured", False),
                "status": conn_map.get("gmail", {}).get("status", "disconnected"),
                "account": conn_map.get("gmail", {}).get("account"),
                "redirect_uri": conn_map.get("gmail", {}).get("redirect_uri")
            },
            {
                "id": "notion",
                "name": "Notion",
                "category": "docs",
                "type": "connector",
                "configured": True,
                "status": notion_status.get("status", "not_connected"),
                "waiting": notion_status.get("waiting", False)
            },
            {
                "id": "whatsapp",
                "name": "WhatsApp Business",
                "category": "comms",
                "type": "webhook",
                "configured": wa_status.get("webhook_verify_token_configured", True),
                "status": wa_status.get("status", "ready"),
                "webhook_url": wa_status.get("webhook_url")
            }
        ]
    }


# ---------- whatsapp routing & webhook ----------

@public.get("/whatsapp/webhook")
async def whatsapp_webhook_verify(request: Request):
    """Meta WhatsApp Webhook verification handshake or browser status check."""
    mode = request.query_params.get("hub.mode", "")
    token = request.query_params.get("hub.verify_token", "")
    challenge = request.query_params.get("hub.challenge", "")
    if mode or token or challenge:
        verified_challenge = whatsapp.verify_token(mode, token, challenge)
        return PlainTextResponse(verified_challenge)

    # The browser status page: not part of Meta's handshake, so it needs a real session.
    await auth.authenticate_header(request.headers.get("Authorization"))
    conn = await whatsapp.get_evolution_connection_state()
    return {
        "status": "active",
        "gateway": "WhatsApp Webhook Gateway (Evolution API & Meta Cloud API)",
        "instance": whatsapp.EVOLUTION_INSTANCE,
        "connection_state": conn.get("instance", {}).get("state", "open"),
        "note": "Incoming WhatsApp messages are received via HTTP POST."
    }


@public.post("/whatsapp/webhook")
async def whatsapp_webhook_post(request: Request):
    """Receive incoming WhatsApp messages (Meta Cloud API format or direct simulation)."""
    try:
        body = await request.json()
    except Exception:
        raise ApiError(400, "Payload harus berupa JSON valid")
    
    messages = whatsapp.parse_webhook_payload(body)
    if not messages:
        return {"status": "ok", "processed": 0, "messages": []}

    results = []
    for m in messages:
        msg_id = m.get("message_id")
        if msg_id and whatsapp.is_duplicate_message(msg_id):
            log.info("Skipping duplicate WhatsApp message_id: %s from %s", msg_id, m.get("sender"))
            continue
        owner = await auth.service_user(m.get("bot_id"))
        res = await whatsapp.route_and_process_message(
            user_id=owner,
            sender=m["sender"],
            customer_name=m["customer_name"],
            message=m["message"],
            requested_bot=m.get("bot_id"),
            metadata=m.get("raw")
        )
        results.append(res)
    return {"status": "ok", "processed": len(results), "messages": results}


@api.post("/whatsapp/simulate")
async def whatsapp_simulate(request: Request):
    """Frontend & CS test endpoint to simulate an incoming customer WhatsApp message and test routing."""
    body = await body_of(request)
    sender = body.get("sender") or "6281234567890"
    name = body.get("customer_name") or "Pelanggan"
    msg = body.get("message")
    if not msg or not str(msg).strip():
        raise ApiError(400, "Pesan wajib diisi")
    bot = body.get("bot_id")
    return await whatsapp.route_and_process_message(
        user_id=current_user(),
        sender=str(sender).strip(),
        customer_name=str(name).strip(),
        message=str(msg).strip(),
        requested_bot=bot
    )


@api.get("/whatsapp/messages", dependencies=[Depends(platform_only)])
async def whatsapp_list_messages(sender: str | None = None, limit: int = 50):
    """Retrieve logged WhatsApp interactions."""
    return await whatsapp.list_messages(current_user(), limit=limit, sender=sender)


@api.get("/whatsapp/takeover", dependencies=[Depends(platform_only)])
async def whatsapp_get_takeover():
    """List all customers currently in human takeover mode (bot paused)."""
    return {"paused_senders": whatsapp.get_paused_senders()}


@api.post("/whatsapp/takeover", dependencies=[Depends(platform_only)])
async def whatsapp_toggle_takeover(request: Request):
    """Pause or resume automatic bot replies for a specific customer."""
    body = await body_of(request)
    sender = body.get("sender")
    action = body.get("action", "pause")
    if not sender:
        raise ApiError(400, "Nomor sender wajib diisi")
    if action == "pause":
        duration = int(body.get("duration", 7200))
        whatsapp.pause_sender(sender, duration)
        return {"status": "ok", "sender": sender, "action": "paused", "duration": duration}
    else:
        whatsapp.resume_sender(sender)
        return {"status": "ok", "sender": sender, "action": "resumed"}


@api.get("/whatsapp/qr", dependencies=[Depends(platform_only)])
async def whatsapp_get_qr(request: Request, format: str | None = None):
    """Retrieve WhatsApp QR code for Evolution API connection."""
    data = await whatsapp.get_evolution_qr()
    if format == "json" or "application/json" in request.headers.get("accept", ""):
        return data
    
    b64 = data.get("base64")
    err = data.get("error")
    
    html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>WhatsApp Web QR Code - Pegawai AI</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body {{
            background: #0f172a;
            color: #f8fafc;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            margin: 0;
            padding: 20px;
        }}
        .card {{
            background: #1e293b;
            padding: 30px;
            border-radius: 16px;
            box-shadow: 0 10px 25px rgba(0,0,0,0.5);
            text-align: center;
            max-width: 420px;
            width: 100%;
            border: 1px solid #334155;
        }}
        h2 {{ margin-top: 0; color: #38bdf8; }}
        .qr-container {{
            background: white;
            padding: 16px;
            border-radius: 12px;
            display: inline-block;
            margin: 20px 0;
        }}
        .qr-container img {{
            display: block;
            width: 260px;
            height: 260px;
        }}
        .steps {{
            text-align: left;
            font-size: 14px;
            line-height: 1.6;
            color: #94a3b8;
            background: #0f172a;
            padding: 14px 18px;
            border-radius: 8px;
            margin-top: 15px;
        }}
        .badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 600;
            background: #10b981;
            color: white;
            margin-bottom: 10px;
        }}
        .btn {{
            background: #2563eb;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 8px;
            font-size: 14px;
            font-weight: 600;
            cursor: pointer;
            margin-top: 15px;
            text-decoration: none;
            display: inline-block;
        }}
        .btn:hover {{ background: #1d4ed8; }}
    </style>
</head>
<body>
    <div class="card">
        <span class="badge">Evolution API v2 • Baileys Engine</span>
        <h2>Sambungkan WhatsApp</h2>
        <p style="font-size: 14px; color: #94a3b8; margin: 0;">Scan QR code di bawah menggunakan aplikasi WhatsApp di HP Anda:</p>
        
        {f'<div class="qr-container"><img src="{b64}" alt="WhatsApp QR Code" /></div>' if b64 else f'<div style="padding: 40px; color: #f87171;">{err or "Memuat QR code atau sudah terhubung... Silakan refresh."}</div>'}
        
        <div class="steps">
            <strong>Cara Menghubungkan:</strong>
            <ol style="margin: 8px 0 0 18px; padding: 0;">
                <li>Buka WhatsApp di HP Anda</li>
                <li>Pilih <strong>Perangkat Tertaut (Linked Devices)</strong></li>
                <li>Ketuk <strong>Tautkan Perangkat</strong></li>
                <li>Arahkan kamera ke QR Code di atas</li>
            </ol>
        </div>
        <a href="" onclick="window.location.reload(); return false;" class="btn">🔄 Refresh QR Code</a>
    </div>
</body>
</html>"""
    from fastapi.responses import HTMLResponse
    return HTMLResponse(content=html)


@api.get("/whatsapp/connection", dependencies=[Depends(platform_only)])
async def whatsapp_get_connection():
    """Inspect live connection state from Evolution API."""
    return await whatsapp.get_evolution_connection_state()


@api.get("/whatsapp/status")
async def whatsapp_get_status():
    """Inspect WhatsApp routing gateway health and configuration."""
    return await whatsapp.get_status()


# ---------- approvals of risky agent actions ----------

@api.get("/actions")
async def list_actions(status: str | None = None):
    return await actions.list_actions(current_user(), status)


@api.post("/actions/{aid}/approve", dependencies=[Depends(admin_only)])
async def approve_action(aid: str):
    return await actions.approve(current_user(), aid)


@api.post("/actions/{aid}/reject", dependencies=[Depends(admin_only)])
async def reject_action(aid: str):
    return await actions.reject(current_user(), aid)


@api.get("/export/history")
async def export_history():
    data = await settings.export_history(current_user())
    return JSONResponse(jsonable_encoder(data), headers={"Content-Disposition": 'attachment; filename="riwayat-chat.json"'})


# ---------- sequences (multi-turn runs that continue on the server) ----------

@api.post("/bots/{bot_id}/sequences", status_code=202, dependencies=[Depends(admin_only)])
async def create_sequence(bot_id: str, request: Request):
    return await sequences.create(current_user(), bot_id, await body_of(request))


@api.get("/sequences")
async def list_sequences(case_id: str | None = None, limit: int = 1):
    return await sequences.list_for(current_user(), case_id, limit)


@api.get("/sequences/{sid}")
async def get_sequence(sid: str):
    return await sequences.get_view(current_user(), _seq_id(sid))


@api.post("/sequences/{sid}/stop", dependencies=[Depends(admin_only)])
async def stop_sequence(sid: str):
    return await sequences.stop(current_user(), _seq_id(sid))


def _seq_id(v: str) -> str:
    try:
        return str(uuid.UUID(v))
    except ValueError:
        raise ApiError(404, "Urutan tidak ditemukan")


# ---------- schedules ----------

@api.get("/schedules")
async def list_schedules():
    return await scheduler.views(current_user())


@api.post("/schedules", status_code=201, dependencies=[Depends(admin_only)])
async def create_schedule(request: Request):
    return await scheduler.create(current_user(), await body_of(request))


@api.post("/schedules/{sid}/pause", dependencies=[Depends(admin_only)])
async def pause_schedule(sid: str):
    return await scheduler.pause(current_user(), _sched_id(sid))


@api.post("/schedules/{sid}/resume", dependencies=[Depends(admin_only)])
async def resume_schedule(sid: str):
    return await scheduler.resume(current_user(), _sched_id(sid))


@api.delete("/schedules/{sid}", status_code=204, dependencies=[Depends(admin_only)])
async def delete_schedule(sid: str):
    await scheduler.delete(current_user(), _sched_id(sid))


def _sched_id(v: str) -> str:
    try:
        return str(uuid.UUID(v))
    except ValueError:
        raise ApiError(404, "Jadwal tidak ditemukan")


# ---------- groups ----------

@api.get("/groups")
async def list_groups():
    return await groups.list_groups(current_user(), current_actor(), is_admin())


@api.post("/groups", status_code=201, dependencies=[Depends(admin_only)])
async def create_group(request: Request):
    b = await body_of(request)
    return await groups.create_group(current_user(), b.get("name"), b.get("bot_ids"), b.get("human_ids"))


@api.patch("/groups/{gid}", dependencies=[Depends(admin_only)])
async def update_group(gid: str, request: Request):
    b = await body_of(request)
    return await groups.update_group(current_user(), _uuid(gid), b.get("name"), b.get("bot_ids"), b.get("human_ids"))


@api.delete("/groups/{gid}", status_code=204, dependencies=[Depends(admin_only)])
async def delete_group(gid: str):
    await groups.delete_group(current_user(), _uuid(gid))


def _uuid(v: str) -> str:
    try:
        return str(uuid.UUID(v))
    except ValueError:
        raise ApiError(404, "Grup tidak ditemukan")


@api.get("/groups/{gid}/live")
async def group_live(gid: str):
    return await groups.live(current_user(), gid, current_actor(), is_admin())


@api.get("/groups/{gid}/messages")
async def group_messages(gid: str, before: int | None = None, limit: int = 50):
    return await groups.list_messages(current_user(), _uuid(gid), before, limit, current_actor(), is_admin())


@api.post("/groups/{gid}/messages", status_code=202)
async def send_group_message(gid: str, request: Request):
    """Anyone in the group (admin or member) may post: a message names the sender for the room."""
    b = await body_of(request)
    actor = await db.q1("select id, name from users where id = %s", current_actor())
    return await groups.send(current_user(), _uuid(gid), b.get("text"), b.get("mode") or "queue",
                             b.get("kb_items"), sender=actor)


@api.post("/groups/{gid}/messages/{message_id}/steer")
async def steer_group_message(gid: str, message_id: int):
    return await groups.steer_queued(current_user(), _uuid(gid), message_id)


@api.delete("/groups/{gid}/messages/{message_id}/queued")
async def cancel_group_message(gid: str, message_id: int):
    return await groups.cancel_queued(current_user(), _uuid(gid), message_id)


@api.post("/groups/{gid}/plans/{message_id}/approve")
async def approve_plan(gid: str, message_id: int):
    return await tasks.approve_plan(current_user(), _uuid(gid), message_id)


@api.post("/groups/{gid}/plans/{message_id}/cancel")
async def cancel_plan(gid: str, message_id: int):
    return await tasks.cancel_plan(current_user(), _uuid(gid), message_id)


@api.post("/groups/{gid}/plans/{message_id}/revise", status_code=202)
async def revise_plan(gid: str, message_id: int, request: Request):
    return await tasks.revise_plan(current_user(), _uuid(gid), message_id, (await body_of(request)).get("feedback"))


@api.post("/groups/{gid}/stop")
async def stop_group(gid: str):
    return await groups.stop(current_user(), _uuid(gid), current_actor(), is_admin())


@api.get("/groups/{gid}/links")
async def list_group_links(gid: str):
    return await group_sync.list_links(current_user(), _uuid(gid), current_actor(), is_admin())


@api.post("/groups/{gid}/links/telegram/start", status_code=201, dependencies=[Depends(admin_only)])
async def start_group_telegram_link(gid: str):
    return await group_sync.start_telegram_pairing(current_user(), _uuid(gid))


@api.delete("/groups/{gid}/links/{link_id}", status_code=204, dependencies=[Depends(admin_only)])
async def delete_group_link(gid: str, link_id: str):
    await group_sync.unlink(current_user(), _uuid(gid), link_id)


# ---------- tasks ----------

def _task_id(v: str) -> str:
    return tasks._task_uuid(v)


@api.get("/tasks/board")
async def tasks_board(agent: str | None = None, group: str | None = None, q: str | None = None, archived: bool = False):
    return await tasks.board(current_user(), agent or None, _uuid(group) if group else None, q, archived)


@api.post("/tasks", status_code=201, dependencies=[Depends(admin_only)])
async def create_task(request: Request):
    return await tasks.create(current_user(), await body_of(request))


@api.get("/tasks/{tid}")
async def get_task(tid: str):
    return await tasks.detail(current_user(), _task_id(tid))


@api.patch("/tasks/{tid}", dependencies=[Depends(admin_only)])
async def edit_task(tid: str, request: Request):
    return await tasks.edit(current_user(), _task_id(tid), await body_of(request))


@api.post("/tasks/{tid}/comments", status_code=201)
async def comment_task(tid: str, request: Request):
    return await tasks.comment(current_user(), _task_id(tid), (await body_of(request)).get("text"))


@api.post("/tasks/{tid}/{verb}", dependencies=[Depends(admin_only)])
async def task_verb(tid: str, verb: str, request: Request):
    return await tasks.do(current_user(), _task_id(tid), verb, await body_of(request))


# ---------- activity, events, office ----------

@api.get("/activity")
async def activity(bot: str | None = None, status: str | None = None, limit: int = 100, before: int | None = None,
                   session_id: str | None = None, group_id: str | None = None):
    limit = max(1, min(limit, 500))
    group_id = _uuid(group_id) if group_id else None
    if status not in (None, "ok", "error"):
        raise ApiError(400, "Status harus ok atau error")
    rows = await db.q(
        "select e.id, e.created_at as time, r.bot_id as bot, b.name as bot_name, e.payload->>'tool' as tool, "
        "case when e.payload->>'error' = 'true' then 'error' else 'ok' end as status, "
        "(e.payload->>'duration')::float as duration, "
        "coalesce(nullif(e.payload->>'preview', ''), s.payload->>'preview') as preview, r.id as run_id, r.kind, "
        "coalesce(g.name, 'Chat') as source "
        "from run_events e join runs r on r.id = e.run_id join bots b on b.id = r.bot_id "
        "left join groups g on g.id = r.group_id "
        # lateral + limit 1: a run can store several tool.started events with the same tool_call_id, and a plain
        # join then repeated the completed row (duplicate ids in the activity list)
        "left join lateral (select s.payload from run_events s where s.run_id = e.run_id and s.type = 'tool.started' "
        "and s.payload->>'tool_call_id' = e.payload->>'tool_call_id' and e.payload ? 'tool_call_id' "
        "order by s.id desc limit 1) s on true "
        "where e.type = 'tool.completed' and r.user_id = %s and (%s::text is null or r.bot_id = %s) "
        "and (%s::text is null or (case when e.payload->>'error' = 'true' then 'error' else 'ok' end) = %s) "
        "and (%s::bigint is null or e.id < %s) and (%s::text is null or r.session_id = %s) "
        "and (%s::uuid is null or r.group_id = %s) order by e.id desc limit %s",
        current_user(), bot, bot, status, status, before, before, session_id, session_id, group_id, group_id, limit)
    return rows


def _scope(session_id: str | None, group_id: str | None) -> tuple[str | None, str | None]:
    if bool(session_id) == bool(group_id):
        raise ApiError(400, "Isi salah satu: session_id atau group_id")
    return session_id, _uuid(group_id) if group_id else None


@api.get("/usage")
async def usage_of(session_id: str | None = None, group_id: str | None = None):
    """With session_id or group_id: that conversation (tokens, USD cost, month block). With neither: the month view of the
    account (period, cost, limit, remaining, percent, state, basis, by agent / model / day)."""
    uid = current_user()
    limit = (await engine.get_plan(uid))["monthly_usd"]
    if session_id is None and group_id is None:
        return await costs.month(uid, limit)
    sid, gid = _scope(session_id, group_id)
    return await usage.conversation(uid, sid, gid, limit)


@api.get("/usage/bots")
async def usage_bots(period: str = "month"):
    if period not in ("month", "all"):
        raise ApiError(400, "Periode harus month atau all")
    return await usage.per_bot(current_user(), period)


@api.get("/thinking")
async def thinking(session_id: str | None = None, group_id: str | None = None):
    """Thinking per bot turn of one conversation, oldest first. Running turns are included even when still empty."""
    sid, gid = _scope(session_id, group_id)
    col, val = ("r.group_id", gid) if gid else ("r.session_id", sid)
    return await db.q(
        "select * from (select r.id as run_id, r.bot_id, r.status, r.created_at, r.started_at, r.finished_at, r.reasoning, "
        "floor(extract(epoch from r.finished_at - coalesce(r.started_at, r.created_at)))::int as seconds from runs r "
        f"where r.user_id = %s and {col} = %s and (r.reasoning is not null or r.status = any(%s)) "
        "order by r.created_at desc limit 50) t order by created_at", current_user(), val, list(engine.ACTIVE))


@api.get("/events")
async def events():
    """Live updates for this business. The shared stream carries opaque status events only; conversation frames
    (group messages, handover with a customer name) go to the workspace's tenant key, which every member of this
    business subscribes to and no other workspace does. The person's own key carries per-person frames."""
    keys = tuple(dict.fromkeys(("*", f"user:{current_user()}", f"user:{current_actor()}")))
    q = hub.subscribe_many(*keys)
    return sse_response(_pump(keys, q))


@api.get("/office")
async def office():
    uid = current_user()
    group_list, bot_list = await asyncio.gather(
        groups.list_groups(uid, current_actor(), is_admin()),
        bots.list_bots(uid),
    )
    by_gid: dict[str, list[dict]] = {}
    if group_list:
        gids = [g["id"] for g in group_list]
        rows = await db.q(
            """
            SELECT group_id, id, author, bot_id, text, created_at
            FROM (
                SELECT group_id, id, author, bot_id, text, created_at,
                       ROW_NUMBER() OVER (PARTITION BY group_id ORDER BY id DESC) AS rn
                FROM group_messages
                WHERE group_id = ANY(%s::uuid[])
            ) t
            WHERE rn <= 5
            ORDER BY group_id, id ASC
            """,
            gids,
        )
        for r in rows:
            gid = str(r.pop("group_id"))
            by_gid.setdefault(gid, []).append(r)
    gs = [{**g, "messages": by_gid.get(str(g["id"]), [])} for g in group_list]
    return {"bots": bot_list, "groups": gs}


# ---------- evaluations ----------

@api.get("/evaluations", dependencies=[Depends(platform_only)])
async def list_evaluations():
    return await evaluations.list_all(current_user())


@api.get("/evaluations/summary", dependencies=[Depends(platform_only)])
async def evaluations_summary():
    return await evaluations.summary(current_user())


@api.post("/evaluations", status_code=201, dependencies=[Depends(admin_only), Depends(platform_only)])
async def create_evaluation(request: Request):
    return await evaluations.create(current_user(), await body_of(request))


@api.patch("/evaluations/{eid}", dependencies=[Depends(admin_only), Depends(platform_only)])
async def update_evaluation(eid: str, request: Request):
    return await evaluations.update(current_user(), eid, await body_of(request))


# ---------- Master Template & Hermes Config Alignment (Sprint 5 Day 3) ----------

@api.get("/templates/master")
async def get_master_templates():
    """Retrieve the master agent template catalog and schema definition."""
    return master_template.list_master_templates()


@api.get("/templates/master/{role_id}")
async def get_master_template_by_id(role_id: str):
    """Retrieve full master template files and schema for a specific role."""
    return master_template.get_template_detail(role_id)


# `/templates/{code}` is declared after the literal `/templates/master` routes so those keep matching first.
@api.get("/templates/{code}")
async def template_detail(code: str):
    return await bots.template_detail(code, current_user())


@api.post("/templates/render")
async def render_template_endpoint(request: Request):
    """Render a master template with client-specific context variables."""
    b = await body_of(request)
    role_id = b.get("role_id", "")
    variables = b.get("variables", {})
    if not role_id:
        raise ApiError(400, "role_id wajib diisi")
    return master_template.render_template(role_id, variables)


@api.get("/hermes/config-mapping")
async def get_hermes_config_mapping():
    """Retrieve Hermes installed configuration mechanism and Master Template mapping specification."""
    return master_template.get_hermes_config_mapping()


@api.get("/bots/{bot_id}/permissions")
async def get_bot_permissions_endpoint(bot_id: str):
    """Retrieve unified Model, Provider, Reasoning Effort, FastMCP Tier, and KB boundaries for an agent."""
    return await master_template.get_bot_permissions(bot_id, current_user())


@api.patch("/bots/{bot_id}/permissions", dependencies=[Depends(admin_only)])
async def update_bot_permissions_endpoint(bot_id: str, request: Request):
    """Update agent's Model, Provider, Reasoning Effort, and MCP/KB permissions."""
    b = await body_of(request)
    return await master_template.update_bot_permissions(bot_id, b, current_user())


# ---------- telegram routing & webhook (Sprint 5 Day 4) ----------

@public.post("/telegram/webhook")
async def telegram_webhook_endpoint(
    request: Request,
    background_tasks: BackgroundTasks,
    x_telegram_bot_api_secret_token: Optional[str] = Header(None, alias="X-Telegram-Bot-Api-Secret-Token")
):
    """Accept a Telegram update and answer 200 at once; Managed Bots updates go to R3 onboarding, others run the agent turn."""
    b = await body_of(request)
    if b.get("managed_bot"):
        bot_channels.require_manager_webhook_secret(x_telegram_bot_api_secret_token)
        background_tasks.add_task(bot_channels.process_managed_bot_update, b)
        return {"ok": True, "status": "managed_bot_accepted"}
    telegram.require_webhook_secret(x_telegram_bot_api_secret_token)
    background_tasks.add_task(telegram.process_telegram_update_in_background, b, x_telegram_bot_api_secret_token)
    return {"ok": True, "status": "accepted"}


@public.post("/telegram/manager-webhook")
async def telegram_manager_webhook_endpoint(
    request: Request,
    x_telegram_bot_api_secret_token: Optional[str] = Header(None, alias="X-Telegram-Bot-Api-Secret-Token")
):
    """Dedicated webhook for Telegram Bot API 9.6 `managed_bot` onboarding updates (@pegawai_ai_bot)."""
    b = await body_of(request)
    bot_channels.require_manager_webhook_secret(x_telegram_bot_api_secret_token)
    return await bot_channels.process_managed_bot_update(b)


@public.post("/telegram/webhook/{bot_id}")
async def telegram_webhook_bot_endpoint(
    bot_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    x_telegram_bot_api_secret_token: Optional[str] = Header(None, alias="X-Telegram-Bot-Api-Secret-Token")
):
    """Receive Telegram updates for one bot's own webhook; the chat is bound to that bot (owner-checked)."""
    b = await body_of(request)
    telegram.require_webhook_secret(x_telegram_bot_api_secret_token)
    background_tasks.add_task(telegram.process_telegram_update_in_background, b, x_telegram_bot_api_secret_token,
                              forced_bot_id=bot_id)
    return {"ok": True, "status": "accepted"}


@api.get("/telegram/status")
async def telegram_status_endpoint():
    """Inspect Telegram Bot webhook configuration, active sessions, and status."""
    return telegram.get_telegram_status()


@api.post("/telegram/send", dependencies=[Depends(admin_only)])
async def telegram_send_endpoint(request: Request):
    """Outbound Telegram message dispatcher for agent notifications."""
    b = await body_of(request)
    chat_id = b.get("chat_id")
    text = b.get("text")
    if not chat_id or not text:
        raise ApiError(400, "chat_id dan text wajib diisi")
    parse_mode = b.get("parse_mode")
    mock = b.get("mock", False)
    return await telegram.send_telegram_message(int(chat_id), text, parse_mode=parse_mode, mock=mock)


@api.post("/telegram/simulate", dependencies=[Depends(admin_only)])
async def telegram_simulate_endpoint(request: Request):
    """Test endpoint to simulate incoming Telegram message without needing live Telegram credentials."""
    b = await body_of(request)
    text = b.get("text", "")
    chat_id = b.get("chat_id", 999888111)
    sender_name = b.get("sender_name", "User Uji")
    bot_id = b.get("bot_id")
    simulated_update = {
        "update_id": int(time.time() * 1000) % 10000000,
        "message": {
            "message_id": int(time.time()),
            "from": {"id": chat_id, "first_name": sender_name, "is_bot": False},
            "chat": {"id": chat_id, "type": "private"},
            "date": int(time.time()),
            "text": text
        }
    }
    secret = b.get("secret_token") or telegram.TELEGRAM_WEBHOOK_SECRET
    return await telegram.process_telegram_update(simulated_update, secret, forced_bot_id=bot_id or None)


# ---------- five-layer memory blueprint & benchmark (Sprint 5 Day 4) ----------

@api.get("/memory/blueprint")
async def get_memory_blueprint_endpoint():
    """Retrieve full Five-Layer Memory Architecture Blueprint and 7-Candidate Benchmark."""
    return memory_blueprint.get_memory_blueprint_summary()


@api.get("/memory/layers")
async def get_memory_layers_endpoint():
    """Inspect status and capabilities of all 5 target memory layers."""
    return {
        "layers": memory_blueprint.MEMORY_LAYERS_SPEC,
        "status_summary": {
            "layer_1_session": "AVAILABLE",
            "layer_2_employee": "AVAILABLE_AND_PARTIAL",
            "layer_3_customer": "PLANNED",
            "layer_4_project": "PLANNED",
            "layer_5_long_term": "PLANNED"
        }
    }


@api.post("/memory/tenant/validate-isolation")
async def validate_tenant_isolation_endpoint(request: Request):
    """Execute automated negative security validation tests across 5 threat scenarios."""
    b = await body_of(request)
    tenant_a = b.get("tenant_a", "tenant_alpha_corp")
    tenant_b = b.get("tenant_b", "tenant_beta_ltd")
    return memory_blueprint.validate_tenant_isolation(tenant_a, tenant_b)



app.include_router(public)
app.include_router(api)
app.router.routes.append(bridge_app.route())
