"""Authentication, password hashing, and JWT token management for Pegawai AI.

The signing secret is JWT_SECRET, never BFF_API_KEY: rotating the dev proxy key must not let anyone mint
a session. Each token carries `tv` (the user's token_version); /auth/logout bumps that column, so every
token issued before the logout stops working without keeping a denylist.
"""
import asyncio
import hashlib
import hmac
import logging
import re
import secrets
import time
import uuid

import jwt

from . import cache, config, db
from .errors import ApiError

log = logging.getLogger(__name__)
ALGORITHM = "HS256"
TOKEN_EXPIRY_SECONDS = 7 * 86400  # 7 days
MIN_SECRET_CHARS = 32

# Basic abuse guard shared by login and register. An in-memory sliding window per client address is enough
# for one BFF process; a deployment behind several workers can move this to its reverse proxy without
# changing the screens. A normal person never comes close to the limit.
AUTH_RATE_WINDOW = 300.0
AUTH_RATE_MAX = 60
_auth_hits: dict[str, list[float]] = {}
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_MISSING_SECRET = ("JWT_SECRET belum diatur. Isi bff/.env dengan JWT_SECRET=<acak 32+ karakter, "
                   "berbeda dari BFF_API_KEY>, lalu nyalakan ulang BFF.")


def validate_config() -> None:
    """Called at startup: an installation without its own signing secret must fail loudly, not fall back."""
    if not config.JWT_SECRET:
        raise RuntimeError(_MISSING_SECRET)
    if len(config.JWT_SECRET) < MIN_SECRET_CHARS:
        raise RuntimeError(f"JWT_SECRET terlalu pendek (minimal {MIN_SECRET_CHARS} karakter). Buat nilai acak baru.")
    if config.BFF_API_KEY and config.JWT_SECRET == config.BFF_API_KEY:
        raise RuntimeError("JWT_SECRET tidak boleh sama dengan BFF_API_KEY. Buat nilai acak terpisah untuk JWT_SECRET.")


def _get_secret() -> str:
    validate_config()
    return config.JWT_SECRET


def check_auth_rate(client: str | None, now: float | None = None) -> None:
    """Refuse login or signup after too many attempts from one address in the window (shared by both)."""
    key = (client or "").strip() or "unknown"
    t = time.monotonic() if now is None else now
    hits = [x for x in _auth_hits.get(key, []) if t - x < AUTH_RATE_WINDOW]
    if len(hits) >= AUTH_RATE_MAX:
        _auth_hits[key] = hits
        raise ApiError(429, "Terlalu banyak percobaan masuk. Coba lagi beberapa menit lagi.")
    hits.append(t)
    _auth_hits[key] = hits
    if len(_auth_hits) > 10000:  # a flood of addresses must not grow this process without limit
        _auth_hits.clear()


def bearer_token(authorization: str | None) -> str | None:
    """The token from `Authorization: Bearer <token>`, or None when there is no usable header."""
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    return token or None


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """Hashes a password with PBKDF2-HMAC-SHA256 (100,000 iterations). Returns (password_hash, salt)."""
    if not salt:
        salt = secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000).hex()
    return hashed, salt


def verify_password(password: str, salt: str, password_hash: str) -> bool:
    """Verifies a password against the stored salt and hash using timing-safe comparison."""
    if not salt or not password_hash:
        return False
    computed_hash = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000).hex()
    return hmac.compare_digest(computed_hash, password_hash)


def create_token(user_id: str, email: str, role: str = "member", name: str = "", token_version: int = 0) -> str:
    """Creates a signed JWT access token. `tv` ties it to the user's current token_version."""
    now = int(time.time())
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "name": name,
        "tv": int(token_version or 0),
        "iat": now,
        "exp": now + TOKEN_EXPIRY_SECONDS
    }
    return jwt.encode(payload, _get_secret(), algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    """Validates and decodes a JWT token. Raises ApiError(401) on failure."""
    try:
        return jwt.decode(token, _get_secret(), algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise ApiError(401, "Sesi login telah kedaluwarsa. Silakan login kembali.")
    except Exception:
        raise ApiError(401, "Token autentikasi tidak valid atau rusak. Silakan login kembali.")


def _public_user(row: dict) -> dict:
    d = dict(row)
    d.pop("token_version", None)
    d.pop("salt", None)
    d.pop("password_hash", None)
    if d.get("created_at") and hasattr(d["created_at"], "isoformat"):
        d["created_at"] = d["created_at"].isoformat()
    return d


_USER_TOKEN_CACHE = cache.TTLCache(max_entries=512, default_ttl=30.0)
_USER_PROFILE_CACHE = cache.TTLCache(max_entries=512, default_ttl=30.0)


def invalidate_user_cache(user_id: str | None = None) -> None:
    """Drop cached session and profile entries for one user (or all users when user_id is None)."""
    if user_id is None:
        _USER_TOKEN_CACHE.clear()
        _USER_PROFILE_CACHE.clear()
        return
    _USER_PROFILE_CACHE.invalidate(user_id)
    _USER_TOKEN_CACHE.invalidate_matching(lambda k: isinstance(k, tuple) and len(k) == 2 and k[0] == user_id)


async def get_user_by_id(user_id: str) -> dict | None:
    """Fetches user record by ID (sanitizing password hash and salt), with the workspace they belong to."""
    if db.q1 is _ORIG_DB_Q1:
        hit = _USER_PROFILE_CACHE.get(user_id)
        if hit is not None:
            return dict(hit)
    row = await db.q1(
        "SELECT id, name, email, role, company, plan_id, created_at, is_active, must_change_password, workspace_id, "
        "(SELECT w.name FROM workspaces w WHERE w.id = users.workspace_id) AS workspace_name, "
        "(SELECT w.owner_user_id FROM workspaces w WHERE w.id = users.workspace_id) AS workspace_owner_id, "
        "(SELECT w.plan_id FROM workspaces w WHERE w.id = users.workspace_id) AS workspace_plan_id, "
        "(SELECT p.name FROM workspaces w JOIN plans p ON p.id = w.plan_id WHERE w.id = users.workspace_id) AS workspace_plan_name "
        "FROM users WHERE id = %s", user_id)
    if not row:
        return None
    pub = _public_user(row)
    if db.q1 is _ORIG_DB_Q1:
        _USER_PROFILE_CACHE.set(user_id, pub)
    return dict(pub)


async def load_user_for_token(payload: dict) -> dict:
    """The account behind a signed token, after checking it still exists, is active, and its version matches.

    Raises ApiError(401) for every case: an old token after logout must behave like no session at all.
    The row carries the workspace (`workspace_id`) and its tenant (`tenant_id`, the account that holds the
    workspace's data); `main.require_user` scopes the request by that tenant. An account with no workspace row
    (tests, a fresh installation) is its own tenant, which is the pre-workspace behaviour.
    """
    user_id = payload.get("sub")
    if not isinstance(user_id, str) or not user_id:
        raise ApiError(401, "Token autentikasi tidak valid atau rusak. Silakan login kembali.")
    tv = int(payload.get("tv", 0))
    cache_key = (user_id, tv)
    if db.q1 is _ORIG_DB_Q1:
        hit = _USER_TOKEN_CACHE.get(cache_key)
        if hit is not None:
            return dict(hit)
    row = await db.q1(
        "SELECT id, name, email, role, company, plan_id, created_at, is_active, token_version, must_change_password, "
        "workspace_id, "
        "(SELECT w.tenant_user_id FROM workspaces w WHERE w.id = users.workspace_id) AS tenant_id, "
        "(SELECT w.plan_id FROM workspaces w WHERE w.id = users.workspace_id) AS workspace_plan_id "
        "FROM users WHERE id = %s",
        user_id)
    if not row:
        raise ApiError(401, "Akun Anda tidak ditemukan. Silakan login kembali.")
    if row.get("is_active") is False:
        raise ApiError(401, "Akun ini telah dinonaktifkan. Hubungi administrator perusahaan Anda.")
    if tv != int(row.get("token_version") or 0):
        raise ApiError(401, "Sesi Anda sudah berakhir. Silakan login kembali.")
    if row.get("workspace_plan_id"):
        row["plan_id"] = row["workspace_plan_id"]  # the plan belongs to the workspace, not to the login account
    row.pop("workspace_plan_id", None)
    row["tenant_id"] = row.get("tenant_id") or row["id"]
    pub = _public_user(row)
    if db.q1 is _ORIG_DB_Q1:
        _USER_TOKEN_CACHE.set(cache_key, pub)
    return dict(pub)


async def authenticate_header(authorization: str | None, *, payload: dict | None = None) -> dict:
    """Identity for one API request. Missing, broken, expired, logged-out tokens all raise 401."""
    if payload is None:
        token = bearer_token(authorization)
        if not token:
            raise ApiError(401, "Silakan login terlebih dahulu untuk membuka halaman ini.")
        payload = decode_token(token)
    return await load_user_for_token(payload)


async def revoke_session(authorization: str | None) -> bool:
    """Logout: bump the user's token_version so every token issued before now stops working.

    Best effort for an already-invalid token: there is no session left to revoke, so it returns False.
    """
    token = bearer_token(authorization)
    if not token:
        return False
    try:
        payload = decode_token(token)
    except ApiError:
        return False
    user_id = payload.get("sub")
    if not isinstance(user_id, str) or not user_id:
        return False
    row = await db.q1("UPDATE users SET token_version = token_version + 1 WHERE id = %s RETURNING token_version", user_id)
    invalidate_user_cache(user_id)
    return bool(row)


_ORIG_DB_Q1 = db.q1
_BOT_OWNER_TTL = 3600.0
_FALLBACK = ""  # cache key of the owner used for profiles without a bot row (never a bot id)
_bot_owner_cache: dict[str, tuple[float, str | None]] = {}


def invalidate_bot_owner(bot_id: str | None = None) -> None:
    """Clear cached bot -> owner mapping (one bot, or all plus the fallback owner: needed when an account is deactivated)."""
    if bot_id is None:
        _bot_owner_cache.clear()
    else:
        _bot_owner_cache.pop(bot_id, None)


async def bot_owner(bot_id: str | None) -> str | None:
    """The workspace user that owns this bot, when the bot exists and is not deleted."""
    if not bot_id:
        return None
    if db.q1 is _ORIG_DB_Q1:
        hit = _bot_owner_cache.get(bot_id)
        if hit and time.monotonic() - hit[0] < _BOT_OWNER_TTL:
            return hit[1]
    row = await db.q1("select user_id from bots where id = %s and deleted_at is null", bot_id)
    owner = row["user_id"] if row else None
    if db.q1 is _ORIG_DB_Q1:
        _bot_owner_cache[bot_id] = (time.monotonic(), owner)
    return owner


async def service_user(bot_id: str | None = None) -> str:
    """Identity for a caller that has no user token (webhooks, scheduled work started outside a request).

    Order: the bot's owner in the database, then SERVICE_USER_ID, then the oldest active admin/owner.
    Never a hardcoded tenant: an installation with no owner at all is a configuration error, not 'default'.
    """
    owner = await bot_owner(bot_id)
    if owner:
        return owner
    # Hermes pings the MCP bridge every 3 minutes for each profile, also those without a bot: uncached, that alone keeps the database awake.
    hit = _bot_owner_cache.get(_FALLBACK)
    if db.q1 is _ORIG_DB_Q1 and hit and time.monotonic() - hit[0] < _BOT_OWNER_TTL:
        return hit[1]
    owner = await _fallback_owner()
    if db.q1 is _ORIG_DB_Q1:
        _bot_owner_cache[_FALLBACK] = (time.monotonic(), owner)
    return owner


async def _fallback_owner() -> str:
    if config.SERVICE_USER_ID:
        row = await db.q1("select id from users where id = %s and is_active", config.SERVICE_USER_ID)
        if row:
            return row["id"]
        raise ApiError(500, f"Pengguna layanan '{config.SERVICE_USER_ID}' tidak ditemukan atau tidak aktif.")
    row = await db.q1("select id from users where is_active order by (role in ('admin', 'owner')) desc, created_at asc limit 1")
    if row:
        return row["id"]
    raise ApiError(500, "Belum ada pengguna aktif yang dapat menjadi pemilik pekerjaan ini.")


async def authenticate(email: str, password: str) -> dict:
    """Verifies user credentials and returns (token, user_dict)."""
    if not email or not password:
        raise ApiError(400, "Email dan kata sandi wajib diisi")

    email = email.strip().lower()
    user = await db.q1(
        "SELECT id, name, email, salt, password_hash, role, company, plan_id, is_active, token_version, "
        "must_change_password, workspace_id, "
        "(SELECT w.name FROM workspaces w WHERE w.id = users.workspace_id) AS workspace_name, "
        "(SELECT w.plan_id FROM workspaces w WHERE w.id = users.workspace_id) AS workspace_plan_id "
        "FROM users WHERE LOWER(email) = %s", email)
    if not user:
        raise ApiError(401, "Email atau kata sandi tidak cocok")

    if not user.get("is_active", True):
        raise ApiError(403, "Akun ini telah dinonaktifkan")

    if not user.get("salt") or not user.get("password_hash"):
        raise ApiError(401, "Akun belum memiliki kata sandi yang dikonfigurasi")

    if not await asyncio.to_thread(verify_password, password, user["salt"], user["password_hash"]):
        raise ApiError(401, "Email atau kata sandi tidak cocok")

    token = create_token(user["id"], user["email"], user["role"], user["name"], user.get("token_version") or 0)
    user_data = {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "company": user.get("company") or "Colorbox",
        "plan_id": user.get("workspace_plan_id") or user["plan_id"],
        "workspace_id": user.get("workspace_id"),
        "workspace_name": user.get("workspace_name") or "",
        "must_change_password": bool(user.get("must_change_password")),
    }
    return {"token": token, "user": user_data}


async def ensure_admin_password() -> None:
    """Give the account of a new installation its first password, from ADMIN_PASSWORD.

    An account that already has a password is never touched, so the setting cannot reset a live admin. The value sits
    in a file on the server, so the admin must replace it at the first sign-in.
    """
    if not await db.q1("SELECT id FROM users WHERE id = 'default' AND password_hash IS NULL"):
        return
    if not config.ADMIN_PASSWORD:
        log.warning("The admin account has no password: set ADMIN_PASSWORD and restart to be able to sign in.")
        return
    if len(config.ADMIN_PASSWORD) < 12:
        raise RuntimeError("ADMIN_PASSWORD must be at least 12 characters")
    pw_hash, salt = hash_password(config.ADMIN_PASSWORD)
    await db.ex("UPDATE users SET salt = %s, password_hash = %s, must_change_password = true "
                "WHERE id = 'default' AND password_hash IS NULL", salt, pw_hash)


async def change_password(user_id: str, current: str, new: str) -> dict:
    """A signed-in account replaces its own password (also the forced first change of a new member)."""
    if not isinstance(current, str) or not current:
        raise ApiError(400, "Kata sandi saat ini wajib diisi")
    if not isinstance(new, str) or len(new) < 8:
        raise ApiError(400, "Kata sandi baru minimal 8 karakter")
    if new == current:
        raise ApiError(400, "Kata sandi baru harus berbeda dari kata sandi saat ini")
    row = await db.q1("SELECT id, salt, password_hash FROM users WHERE id = %s", user_id)
    if not row or not row.get("salt") or not row.get("password_hash"):
        raise ApiError(400, "Akun ini belum bisa mengganti kata sandi. Hubungi admin usaha Anda.")
    if not await asyncio.to_thread(verify_password, current, row["salt"], row["password_hash"]):
        raise ApiError(403, "Kata sandi saat ini tidak cocok")
    pw_hash, salt = await asyncio.to_thread(hash_password, new)
    await db.ex("UPDATE users SET salt = %s, password_hash = %s, must_change_password = false WHERE id = %s",
                salt, pw_hash, user_id)
    invalidate_user_cache(user_id)
    return {"ok": True, "message": "Kata sandi berhasil diganti"}


async def register(name: str, email: str, password: str, company: str = "", plan_id: str = "") -> dict:
    """Self-registration: a new business workspace, owned by this account, on the chosen plan.

    Enabled by ALLOW_REGISTER only. The plan is a real row in `plans` (never a name the frontend invented), so a
    request cannot create a workspace on a plan that does not exist. The account is always the owner of its own
    new workspace; accepting an invite is the other way in (see workspace.accept_invite).
    """
    if not config.ALLOW_REGISTER:
        raise ApiError(403, "Pendaftaran akun baru belum dibuka. Hubungi administrator perusahaan Anda untuk dibuatkan akun.")

    name = " ".join(name.split()) if isinstance(name, str) else ""
    company = " ".join(company.split()) if isinstance(company, str) else ""
    email = email.strip().lower() if isinstance(email, str) else ""
    if not 1 <= len(name) <= 60:
        raise ApiError(400, "Nama Anda wajib diisi (maksimal 60 karakter).")
    if not 1 <= len(company) <= 60:
        raise ApiError(400, "Nama usaha wajib diisi (maksimal 60 karakter).")
    if not _EMAIL_RE.match(email) or len(email) > 120:
        raise ApiError(400, "Email belum benar. Contoh: nama@perusahaan.com.")
    if not isinstance(password, str) or len(password) < 8:
        raise ApiError(400, "Kata sandi minimal 8 karakter.")
    plan = await db.q1("select * from plans where id = %s", plan_id) if isinstance(plan_id, str) and plan_id else None
    if not plan:
        raise ApiError(400, "Pilih paket Starter, Pro, atau Bisnis.")

    if await db.q1("select id from users where lower(email) = %s", email):
        raise ApiError(400, "Email ini sudah punya akun. Silakan masuk, atau pakai email lain.")

    user_id = f"user_{uuid.uuid4().hex[:10]}"
    workspace_id = f"ws_{uuid.uuid4().hex[:10]}"
    pw_hash, salt = await asyncio.to_thread(hash_password, password)

    # A new business is its own workspace, owned by the account that registered it. The two rows reference each
    # other (users.workspace_id <-> workspaces.owner_user_id), so the account exists first with no workspace,
    # then the workspace points at it, then the account joins it.
    await db.ex(
        "INSERT INTO users (id, name, email, salt, password_hash, role, company, plan_id) "
        "VALUES (%s, %s, %s, %s, %s, 'owner', %s, %s)",
        user_id, name, email, salt, pw_hash, company, plan["id"]
    )
    await db.ex(
        "INSERT INTO workspaces (id, name, owner_user_id, tenant_user_id, plan_id) VALUES (%s, %s, %s, %s, %s)",
        workspace_id, company, user_id, user_id, plan["id"]
    )
    await db.ex("UPDATE users SET workspace_id = %s WHERE id = %s", workspace_id, user_id)

    token = create_token(user_id, email, "owner", name, 0)
    user_data = {
        "id": user_id,
        "name": name,
        "email": email,
        "role": "owner",
        "company": company,
        "plan_id": plan["id"],
        "workspace_id": workspace_id,
        "workspace_name": company,
        "must_change_password": False,
    }
    return {"token": token, "user": user_data}
