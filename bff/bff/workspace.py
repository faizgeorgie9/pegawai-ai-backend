"""The business workspace ("kantor"): one owner, the people who work there, their roles and their seats.

Every tenant table is still keyed by a `user_id`; for a workspace that key is the workspace's `tenant_user_id`
(the account whose data the business was built from). So "share my AI employees with my staff" is an id
substitution at request time (see `main.require_user`), not a rewrite of 26 tables.

Roles stay free text in `users.role`. Only owner / admin / super_admin are workspace admins; everyone else is an
employee (karyawan) who can chat, read results and usage, and handle customers, but cannot change the workspace.
"""
import hashlib
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from . import auth, config, db, subscription
from .errors import ApiError

# bff/skill_files.py, bff/packages.py and bff/bot_channels.py used to carry their own copies of this rule.
_ADMIN_RE = re.compile(r"^(owner|admin|super_?admin)$", re.I)

ADMIN_ONLY = "Hanya pemilik atau admin usaha yang dapat mengubah bagian ini."
_ROLE_ADMIN = "admin"
_ROLE_MEMBER = "member"
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Invite links: one email, one role, single use, seven days. Only the hash of the token is stored.
INVITE_TTL = timedelta(days=7)
INVITE_STATUS_LABELS = {
    "waiting": "Menunggu",
    "joined": "Sudah bergabung",
    "expired": "Kedaluwarsa",
    "cancelled": "Dibatalkan",
}
_INVITE_GONE = {
    "used": "Tautan undangan ini sudah dipakai. Minta tautan baru ke pemilik usaha.",
    "cancelled": "Undangan ini dibatalkan pemilik usaha. Minta tautan baru.",
    "expired": "Tautan undangan sudah kedaluwarsa. Minta tautan baru ke pemilik usaha.",
    "invalid": "Tautan undangan tidak berlaku. Minta tautan baru ke pemilik usaha.",
}


def is_admin(role: str | None) -> bool:
    """owner / admin / super_admin (any case, `superadmin` too) manage the workspace; every other role does not."""
    return bool(_ADMIN_RE.match((role or "").strip()))


def require_admin(role: str | None) -> None:
    if not is_admin(role):
        raise ApiError(403, ADMIN_ONLY)


def role_label(role: str | None, is_owner: bool = False) -> str:
    """What Pengaturan shows in plain Indonesian: Pemilik / Admin / Karyawan."""
    if is_owner:
        return "Pemilik"
    return "Admin" if is_admin(role) else "Karyawan"


def seat_limit(plan: dict) -> int:
    """Seat allowance: the package's own `max_seats` (2 / 10 / 50) is the single source of truth."""
    return subscription.plan_limits(plan)["max_seats"]


def seat_message(plan_name: str, used: int, limit: int, contact: str | None = None) -> str:
    contact = contact or config.CONTACT_EMAIL
    return (f"Kursi paket {plan_name} sudah penuh ({used} dari {limit}). "
            f"Butuh lebih? Hubungi tim Pegawai AI di {contact}.")


def seats(used: int, plan: dict) -> dict:
    limit = seat_limit(plan)
    return {"used": used, "max": limit, "plan": plan["name"], "contact": config.CONTACT_EMAIL,
            "full": used >= limit}


async def row_for_tenant(tenant_id: str) -> dict | None:
    """The workspace whose data lives under this user id (the session's tenant)."""
    return await db.q1("select * from workspaces where tenant_user_id = %s", tenant_id)


async def _plan(tenant_id: str) -> dict:
    from . import engine  # local: engine imports the rest of the data layer
    return await engine.get_plan(tenant_id)


def _member_view(u: dict, owner_user_id: str | None) -> dict:
    created = u.get("created_at")
    return {"id": u["id"], "name": u["name"], "email": u.get("email") or "",
            "role": u.get("role") or "member", "role_label": role_label(u.get("role"), u["id"] == owner_user_id),
            "is_owner": u["id"] == owner_user_id, "is_active": u.get("is_active") is not False,
            "must_change_password": bool(u.get("must_change_password")),
            "created_at": created.isoformat() if hasattr(created, "isoformat") else created}


async def overview(tenant_id: str) -> dict:
    """Members, seats and the workspace itself — what Pengaturan > Anggota tim renders."""
    ws = await row_for_tenant(tenant_id)
    plan = await _plan(tenant_id)
    owner = (ws or {}).get("owner_user_id")
    if ws:
        rows = await db.q("select id, name, email, role, is_active, must_change_password, created_at "
                          "from users where workspace_id = %s "
                          "order by (id = coalesce(%s, '')) desc, is_active desc, created_at, id", ws["id"], owner)
    else:  # an installation without the membership row yet: the tenant itself is the only member
        rows = await db.q("select id, name, email, role, is_active, must_change_password, created_at "
                          "from users where id = %s", tenant_id)
    members = [_member_view(u, owner) for u in rows]
    used = sum(1 for m in members if m["is_active"])
    return {"workspace": {"id": (ws or {}).get("id"), "name": (ws or {}).get("name") or ""},
            "members": members, "seats": seats(used, plan)}


async def set_member_active(tenant_id: str, member_id: str, is_active: bool, actor_id: str) -> dict:
    """Deactivate (sessions end at once, token_version bumps) or reactivate a member. The owner is never removed."""
    ws = await row_for_tenant(tenant_id)
    if not ws:
        raise ApiError(409, "Ruang kerja belum siap. Muat ulang halaman lalu coba lagi.")
    row = await db.q1("select id, name, email, role, is_active, must_change_password, created_at from users "
                      "where id = %s and workspace_id = %s", member_id, ws["id"])
    if not row:
        raise ApiError(404, "Anggota tidak ditemukan")
    if is_active:
        if row["is_active"]:
            return {"member": _member_view(row, ws["owner_user_id"])}
        plan = await _plan(tenant_id)
        used = (await db.q1("select count(*)::int as n from users where workspace_id = %s and is_active", ws["id"]))["n"]
        limit = seat_limit(plan)
        if used >= limit:
            raise ApiError(402, seat_message(plan["name"], used, limit), upgrade=True,
                           contact=config.CONTACT_EMAIL, plan=plan["name"], used=used, limit=limit)
        row = await db.q1("update users set is_active = true, token_version = token_version + 1 where id = %s "
                          "returning id, name, email, role, is_active, must_change_password, created_at", member_id)
        auth.invalidate_user_cache(member_id)
        return {"member": _member_view(row, ws["owner_user_id"])}

    if row["id"] == ws["owner_user_id"]:
        raise ApiError(403, "Pemilik usaha tidak dapat dinonaktifkan.")
    if row["id"] == actor_id:
        raise ApiError(403, "Anda tidak dapat menonaktifkan akun Anda sendiri.")
    if not row["is_active"]:
        return {"member": _member_view(row, ws["owner_user_id"])}
    row = await db.q1("update users set is_active = false, token_version = token_version + 1 where id = %s "
                      "returning id, name, email, role, is_active, must_change_password, created_at", member_id)
    auth.invalidate_bot_owner()
    auth.invalidate_user_cache(member_id)
    return {"member": _member_view(row, ws["owner_user_id"])}


async def human_ids_of_workspace(tenant_id: str) -> list[str]:
    """Everyone who works in this workspace (used by group membership and event fan-out)."""
    rows = await db.q("select u.id from users u join workspaces w on w.id = u.workspace_id "
                      "where w.tenant_user_id = %s and u.is_active", tenant_id)
    return [r["id"] for r in rows]


# ---------- invite links ("Undang anggota") ----------
# The link is the only way an invite travels: the owner copies it or sends it over WhatsApp. The row keeps
# sha256(token), so a database reader cannot produce a working link, and the link stops working the moment
# the row is accepted, cancelled or past its expiry.

def invite_token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _iso(value) -> str | None:
    return value.isoformat() if hasattr(value, "isoformat") else (value or None)


def _invite_status(row: dict, now: datetime | None = None) -> str:
    if row.get("accepted_at"):
        return "joined"
    if row.get("cancelled_at"):
        return "cancelled"
    now = now or datetime.now(timezone.utc)
    expires = row.get("expires_at")
    if expires is not None and expires <= now:
        return "expired"
    return "waiting"


def _invite_view(row: dict, now: datetime | None = None) -> dict:
    status = _invite_status(row, now)
    return {"id": row["id"], "email": row.get("email") or "", "role": row.get("role") or _ROLE_MEMBER,
            "role_label": role_label(row.get("role")), "status": status,
            "status_label": INVITE_STATUS_LABELS[status], "created_at": _iso(row.get("created_at")),
            "expires_at": _iso(row.get("expires_at")),
            "joined_name": row.get("joined_name") or "", "joined_email": row.get("joined_email") or "",
            "joined_at": _iso(row.get("accepted_at"))}


async def _active_members(workspace_id: str) -> int:
    row = await db.q1("select count(*)::int as n from users where workspace_id = %s and is_active", workspace_id)
    return int((row or {}).get("n") or 0)


async def _pending_invites(workspace_id: str, now: datetime) -> int:
    row = await db.q1("select count(*)::int as n from workspace_invites where workspace_id = %s "
                      "and accepted_at is null and cancelled_at is null and expires_at > %s", workspace_id, now)
    return int((row or {}).get("n") or 0)


async def create_invite(tenant_id: str, email, role, actor_id: str) -> dict:
    """Create a one-use invite link for this workspace. Pending invites hold a seat until they expire."""
    ws = await row_for_tenant(tenant_id)
    if not ws:
        raise ApiError(409, "Ruang kerja belum siap. Muat ulang halaman lalu coba lagi.")
    email = email.strip().lower() if isinstance(email, str) else ""
    if not _EMAIL_RE.match(email) or len(email) > 120:
        raise ApiError(400, "Email anggota belum benar. Contoh: nama@perusahaan.com")
    if role not in (_ROLE_ADMIN, _ROLE_MEMBER):
        raise ApiError(400, "Peran harus Admin atau Karyawan")
    if await db.q1("select 1 as x from users where lower(email) = %s", email):
        raise ApiError(400, "Email ini sudah punya akun. Minta orangnya masuk dengan akun itu, atau pakai email lain.")

    plan = await _plan(tenant_id)
    now = datetime.now(timezone.utc)
    if await db.q1("select id from workspace_invites where workspace_id = %s and lower(email) = %s "
                   "and accepted_at is null and cancelled_at is null and expires_at > %s", ws["id"], email, now):
        raise ApiError(400, "Sudah ada undangan menunggu untuk email ini.")
    used = await _active_members(ws["id"]) + await _pending_invites(ws["id"], now)
    limit = seat_limit(plan)
    if used >= limit:
        raise ApiError(402, seat_message(plan["name"], used, limit), upgrade=True,
                       contact=config.CONTACT_EMAIL, plan=plan["name"], used=used, limit=limit)

    token = secrets.token_urlsafe(32)
    row = await db.q1(
        "insert into workspace_invites (id, workspace_id, email, role, token_hash, created_by, expires_at) "
        "values (%s, %s, %s, %s, %s, %s, %s) "
        "returning id, email, role, created_at, expires_at, accepted_at, cancelled_at",
        f"inv_{uuid.uuid4().hex[:12]}", ws["id"], email, role, invite_token_hash(token), actor_id, now + INVITE_TTL)
    return {"invite": _invite_view(row, now), "token": token, "seats": seats(used + 1, plan)}


async def list_invites(tenant_id: str) -> dict:
    """Every invite of this workspace, newest first, with who joined. Admin-only at the route."""
    ws = await row_for_tenant(tenant_id)
    if not ws:
        return {"invites": []}
    rows = await db.q(
        "select i.id, i.email, i.role, i.created_at, i.expires_at, i.accepted_at, i.cancelled_at, "
        "u.name as joined_name, u.email as joined_email "
        "from workspace_invites i left join users u on u.id = i.accepted_user_id "
        "where i.workspace_id = %s order by i.created_at desc", ws["id"])
    now = datetime.now(timezone.utc)
    return {"invites": [_invite_view(r, now) for r in rows]}


async def cancel_invite(tenant_id: str, invite_id: str, actor_id: str) -> dict:
    """Cancel a pending invite. Its link stops working at once; a joined invite is never removed here."""
    ws = await row_for_tenant(tenant_id)
    if not ws:
        raise ApiError(409, "Ruang kerja belum siap. Muat ulang halaman lalu coba lagi.")
    now = datetime.now(timezone.utc)
    row = await db.q1(
        "update workspace_invites set cancelled_at = %s where id = %s and workspace_id = %s "
        "and accepted_at is null and cancelled_at is null and expires_at > %s "
        "returning id, email, role, created_at, expires_at, accepted_at, cancelled_at",
        now, invite_id, ws["id"], now)
    if not row:
        raise ApiError(404, "Undangan tidak ditemukan atau sudah tidak berlaku.")
    return {"invite": _invite_view(row, now)}


async def _invite_row(token: str) -> dict | None:
    if not isinstance(token, str) or not token.strip():
        return None
    return await db.q1(
        "select i.*, w.name as workspace_name, w.plan_id as workspace_plan_id "
        "from workspace_invites i join workspaces w on w.id = i.workspace_id "
        "where i.token_hash = %s", invite_token_hash(token.strip()))


def _gone(status: str) -> ApiError:
    reason = "used" if status == "joined" else status
    return ApiError(400, _INVITE_GONE.get(reason, _INVITE_GONE["invalid"]), reason=reason)


async def invite_by_token(token: str) -> dict:
    """Public preview of an invite link: who invited you, as what, and whether the link still works."""
    row = await _invite_row(token)
    if not row:
        return {"ok": False, "reason": "invalid", "message": _INVITE_GONE["invalid"]}
    status = _invite_status(row)
    if status != "waiting":
        reason = "used" if status == "joined" else status
        return {"ok": False, "reason": reason, "message": _INVITE_GONE[reason]}
    taken = bool(await db.q1("select 1 as x from users where lower(email) = %s", row["email"]))
    return {"ok": True, "invitation": {
        "business": row.get("workspace_name") or "",
        "email": row.get("email") or "",
        "role": row.get("role") or _ROLE_MEMBER,
        "role_label": role_label(row.get("role")),
        "expires_at": _iso(row.get("expires_at")),
        "email_taken": taken,
    }}


async def accept_invite(token: str, name, password) -> dict:
    """Join the workspace from an invite link: create the invited account (that email only), then sign in.

    Never merges into an existing account: if the invited address already has one, the request stops with a
    plain explanation. The invite is single use; a second open of the same link is refused.
    """
    row = await _invite_row(token)
    if not row:
        raise _gone("invalid")
    status = _invite_status(row)
    if status != "waiting":
        raise _gone(status)
    name = " ".join(name.split()) if isinstance(name, str) else ""
    if not 1 <= len(name) <= 60:
        raise ApiError(400, "Nama Anda wajib diisi (maksimal 60 karakter).")
    if not isinstance(password, str) or len(password) < 8:
        raise ApiError(400, "Kata sandi minimal 8 karakter.")
    email = row["email"]
    if await db.q1("select id from users where lower(email) = %s", email):
        raise ApiError(400, "Email ini sudah punya akun. Masuk dengan akun itu; akun tidak bisa digabung otomatis.",
                       reason="email_taken")

    plan = await db.q1("select * from plans where id = %s", row.get("workspace_plan_id") or "starter")
    now = datetime.now(timezone.utc)
    used = await _active_members(row["workspace_id"])
    limit = seat_limit(plan) if plan else 0
    if plan and used >= limit:
        raise ApiError(402, seat_message(plan["name"], used, limit), upgrade=True,
                       contact=config.CONTACT_EMAIL, plan=plan["name"], used=used, limit=limit)

    claimed = await db.q1(
        "update workspace_invites set accepted_at = %s where id = %s "
        "and accepted_at is null and cancelled_at is null and expires_at > %s returning id",
        now, row["id"], now)
    if not claimed:  # a second tab, or an invite that expired between the read and this write
        current = await _invite_row(token)
        raise _gone(_invite_status(current) if current else "invalid")

    user_id = f"user_{uuid.uuid4().hex[:10]}"
    pw_hash, salt = auth.hash_password(password)
    await db.ex(
        "insert into users (id, name, email, salt, password_hash, role, company, plan_id, workspace_id) "
        "values (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
        user_id, name, email, salt, pw_hash, row["role"], row.get("workspace_name") or "",
        row.get("workspace_plan_id") or "starter", row["workspace_id"])
    await db.ex("update workspace_invites set accepted_user_id = %s where id = %s", user_id, row["id"])

    session = auth.create_token(user_id, email, row["role"], name, 0)
    return {"token": session, "user": {
        "id": user_id, "name": name, "email": email, "role": row["role"],
        "company": row.get("workspace_name") or "", "plan_id": row.get("workspace_plan_id") or "starter",
        "workspace_id": row["workspace_id"], "workspace_name": row.get("workspace_name") or "",
        "must_change_password": False,
    }}
