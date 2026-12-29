"""Package requests ("Permintaan paket"): an owner asks to move to another package, the platform team answers.

Nobody switches a workspace's package by themselves any more (except the platform team). A business owner
picks a package on Pengaturan > Paket & pemakaian; that creates ONE pending request per workspace, which
the people at Pegawai AI (config.PLATFORM_ADMIN_EMAILS) approve or reject. Approval applies the package.

A downgrade must fit before it can be asked for. The owner first picks what to release on the "Sesuaikan
dulu sebelum pindah" screen; the picks travel with the request and are applied only on approval:

  * AI employees and groups are ARCHIVED (`archived_at`), never deleted: memory, history and settings stay;
    an archived row is not counted against the package and does not work until it is activated again.
  * members are DEACTIVATED through the existing `users.is_active` + `token_version` rule. The owner is
    never a choice.

Archived things stay visible in a quiet "Diarsipkan" list (Pengaturan, and the Pegawai AI page); activating
them again is allowed whenever the package has room.
"""
import json
from datetime import datetime

from . import auth, config, costs, db, subscription, workspace
from .errors import ApiError

PENDING = "pending"
STATUS_LABELS = {
    PENDING: "Menunggu konfirmasi tim Pegawai AI",
    "approved": "Disetujui",
    "rejected": "Ditolak",
    "cancelled": "Dibatalkan",
}
# The three capacities a package limits, in the words the screens use.
KINDS = ("bots", "groups", "members")
_KIND_WORDS = {"bots": ("pegawai AI", "pegawai AI"), "groups": ("grup", "grup"), "members": ("anggota tim", "anggota tim")}
_MONTHS = ("Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober",
           "November", "Desember")
PLATFORM_ONLY = "Hanya tim Pegawai AI yang dapat membuka bagian ini."


def is_platform_admin(email: str | None) -> bool:
    """The platform team is defined by ONE list (config.PLATFORM_ADMIN_EMAILS), never by a role string."""
    return (email or "").strip().lower() in config.PLATFORM_ADMIN_EMAILS


async def require_platform_admin(actor_id: str, message: str = PLATFORM_ONLY) -> None:
    row = await db.q1("select email from users where id = %s", actor_id)
    if not row or not is_platform_admin(row.get("email")):
        raise ApiError(403, message)


def _iso(value) -> str | None:
    return value.isoformat() if hasattr(value, "isoformat") else (value or None)


def _id_date(value) -> str:
    """1 Januari 2027 — the day the new month's allowance starts."""
    if isinstance(value, datetime):
        return f"{value.day} {_MONTHS[value.month - 1]} {value.year}"
    return "bulan depan"


def _plan_json(plan: dict) -> dict:
    return {**plan, "monthly_usd": costs.money(plan["monthly_usd"]),
            "max_seats": subscription.plan_limits(plan)["max_seats"]}


def _limits(plan: dict) -> dict:
    return {"bots": int(plan["max_bots"]), "groups": int(plan["max_groups"]),
            "members": subscription.plan_limits(plan)["max_seats"]}


async def _plan(plan_id) -> dict | None:
    if not isinstance(plan_id, str) or not plan_id:
        return None
    return await db.q1("select * from plans where id = %s", plan_id)


async def _current_plan(tenant_id: str) -> dict | None:
    """The workspace's package; the account's own plan is the fallback for an installation with no workspace."""
    return await db.q1(
        "select p.* from users u left join workspaces w on w.id = u.workspace_id "
        "join plans p on p.id = coalesce(w.plan_id, u.plan_id) where u.id = %s", tenant_id)


async def _workspace(tenant_id: str) -> dict | None:
    return await workspace.row_for_tenant(tenant_id)


async def usage(tenant_id: str) -> dict:
    """What counts against the package right now: active AI employees, groups and members.
    Archived rows (archived_at set) and deactivated members are not counted."""
    ws = await _workspace(tenant_id)
    bots = await db.q1("select count(*)::int as n from bots where user_id = %s "
                       "and deleted_at is null and archived_at is null", tenant_id)
    groups = await db.q1("select count(*)::int as n from groups where user_id = %s "
                         "and deleted_at is null and archived_at is null", tenant_id)
    if ws:
        members = await db.q1("select count(*)::int as n from users where workspace_id = %s and is_active", ws["id"])
    else:
        members = await db.q1("select count(*)::int as n from users where id = %s and is_active", tenant_id)
    return {"bots": int((bots or {}).get("n") or 0), "groups": int((groups or {}).get("n") or 0),
            "members": int((members or {}).get("n") or 0)}


def shortfall(counts: dict, plan: dict) -> dict:
    """The capacities the current usage must release before this package fits, with counts.
    Empty when the package fits (an upgrade, or a downgrade within the limits)."""
    limits = _limits(plan)
    out = {}
    for kind in KINDS:
        over = counts[kind] - limits[kind]
        if over > 0:
            out[kind] = {"used": counts[kind], "limit": limits[kind], "release": over}
    return out


def _needs_text(plan: dict, counts: dict, need: dict) -> str:
    """The plain sentence with both sides of the numbers: what the package holds and what is used."""
    fits = (f"Paket {plan['name']} hanya memuat {need['bots']['limit']} pegawai AI, "
            f"{need['groups']['limit']} grup, dan {need['members']['limit']} anggota tim.")
    used = (f"Sekarang terpakai {counts['bots']} pegawai AI, {counts['groups']} grup, "
            f"dan {counts['members']} anggota tim.")
    words = []
    for kind in KINDS:
        if kind in need:
            n = need[kind]["release"]
            words.append(f"{n} {_KIND_WORDS[kind][0]}")
    return f"{fits} {used} Lepas dulu {', '.join(words)}."


def _capacity_message(plan: dict, kind: str, used: int, limit: int) -> str:
    word = "kursi" if kind == "members" else _KIND_WORDS[kind][0]
    return (f"Paket {plan['name']} sudah memuat {limit} {word} (sekarang {used}). "
            f"Arsipkan atau hapus satu dulu, atau ajukan naik paket.")


def _ids(raw, kind: str) -> list[str]:
    if raw is None:
        return []
    if not isinstance(raw, list) or any(not isinstance(x, str) or not x.strip() for x in raw):
        raise ApiError(400, f"Pilihan {_KIND_WORDS[kind][0]} tidak valid.")
    clean = [x.strip() for x in raw]
    if len(set(clean)) != len(clean):
        raise ApiError(400, f"Pilihan {_KIND_WORDS[kind][0]} tidak boleh dobel.")
    return clean


async def _release_items(release: dict | None) -> dict:
    """The chosen items as {id, name} per kind, so a request can name what it will release."""
    rel = release if isinstance(release, dict) else {}
    out: dict[str, list[dict]] = {}
    for kind in KINDS:
        ids = rel.get(kind) if isinstance(rel.get(kind), list) else []
        names = {}
        if ids:
            table = {"bots": "bots", "groups": "groups", "members": "users"}[kind]
            rows = await db.q(f"select id, name from {table} where id = any(%s)", ids)
            # group ids come back as UUID objects; the request stores them as text
            names = {str(r["id"]): r["name"] for r in rows}
        out[kind] = [{"id": i, "name": names.get(i) or i} for i in ids]
    return out


async def _selectable(tenant_id: str, owner_id: str | None) -> dict:
    """What the release screen may offer: everything currently active, the owner never among the members."""
    ws = await _workspace(tenant_id)
    bots = await db.q("select id, name, role from bots where user_id = %s and deleted_at is null "
                      "and archived_at is null order by created_at, id", tenant_id)
    groups = await db.q("select id, name from groups where user_id = %s and deleted_at is null "
                        "and archived_at is null order by created_at", tenant_id)
    if ws:
        members = await db.q("select id, name, email from users where workspace_id = %s and is_active "
                             "and id <> %s order by name", ws["id"], owner_id or "")
    else:
        members = []
    return {"bots": [{"id": b["id"], "name": b["name"], "role": b.get("role") or ""} for b in bots],
            "groups": [{"id": g["id"], "name": g["name"]} for g in groups],
            "members": [{"id": m["id"], "name": m["name"], "email": m.get("email") or ""} for m in members]}


async def _request_row(request_id: str) -> dict | None:
    return await db.q1(
        "select r.*, w.name as business, w.owner_user_id, w.tenant_user_id, "
        "pf.name as from_name, pt.name as to_name "
        "from plan_requests r join workspaces w on w.id = r.workspace_id "
        "join plans pf on pf.id = r.from_plan_id join plans pt on pt.id = r.to_plan_id "
        "where r.id = %s", request_id)


async def _view(row: dict) -> dict:
    return {
        "id": row["id"],
        "status": row["status"],
        "status_label": STATUS_LABELS.get(row["status"], row["status"]),
        "from": {"id": row["from_plan_id"], "name": row.get("from_name") or row["from_plan_id"]},
        "to": {"id": row["to_plan_id"], "name": row.get("to_name") or row["to_plan_id"]},
        "created_at": _iso(row.get("created_at")),
        "decided_at": _iso(row.get("decided_at")),
        "note": row.get("note") or "",
        "release": await _release_items(row.get("release")),
        "business": row.get("business") or "",
    }


async def _recent(tenant_id: str, limit: int = 10) -> dict:
    ws = await _workspace(tenant_id)
    if not ws:
        return {"pending": None, "requests": []}
    rows = await db.q(
        "select r.*, w.name as business, pf.name as from_name, pt.name as to_name "
        "from plan_requests r join workspaces w on w.id = r.workspace_id "
        "join plans pf on pf.id = r.from_plan_id join plans pt on pt.id = r.to_plan_id "
        "where r.workspace_id = %s order by r.created_at desc limit %s", ws["id"], limit)
    views = [await _view(r) for r in rows]
    return {"pending": next((v for v in views if v["status"] == PENDING), None), "requests": views}


async def options(tenant_id: str) -> dict:
    """Everything Pengaturan > Paket renders: the packages, the current one, what is used, what may be
    released, and the workspace's last requests."""
    current = await _current_plan(tenant_id)
    plans = await db.q("select * from plans order by sort")
    recent = await _recent(tenant_id)
    ws = await _workspace(tenant_id)
    return {
        "plan": {"id": (current or {}).get("id") or "", "name": (current or {}).get("name") or ""},
        "plans": [_plan_json(p) for p in plans],
        "usage": await usage(tenant_id),
        "items": await _selectable(tenant_id, (ws or {}).get("owner_user_id")),
        "pending": recent["pending"],
        "requests": recent["requests"],
        "contact": config.CONTACT_EMAIL,
    }


async def create(tenant_id: str, actor_id: str, target_plan_id, release) -> dict:
    """Ask for a package. One pending request per workspace; a downgrade must name what it releases."""
    target = await _plan(target_plan_id)
    if not target:
        raise ApiError(400, "Paket tidak dikenal. Muat ulang halaman lalu coba lagi.")
    ws = await _workspace(tenant_id)
    if not ws:
        raise ApiError(409, "Ruang kerja belum siap. Muat ulang halaman lalu coba lagi.")
    current = await _current_plan(tenant_id)
    if current and current["id"] == target["id"]:
        raise ApiError(400, f"Ruang kerja ini sudah memakai paket {target['name']}.")
    if await db.q1("select id from plan_requests where workspace_id = %s and status = 'pending'", ws["id"]):
        raise ApiError(409, "Sudah ada permintaan paket yang menunggu konfirmasi tim Pegawai AI. "
                            "Batalkan dulu permintaan itu sebelum mengajukan yang lain.")

    counts = await usage(tenant_id)
    need = shortfall(counts, target)
    picked = {kind: _ids((release or {}).get(kind) if isinstance(release, dict) else None, kind) for kind in KINDS}
    for kind in KINDS:
        if kind in need:
            if len(picked[kind]) < need[kind]["release"]:
                raise ApiError(400, _needs_text(target, counts, need), reason="release_required",
                               shortfall=need)
        elif picked[kind]:
            raise ApiError(400, f"Paket {target['name']} masih memuat semua {_KIND_WORDS[kind][0]} Anda; "
                                f"tidak perlu melepas apa pun.")

    # Every chosen item must still be one of this workspace's, owned by it, and not the owner.
    await _check_picks(tenant_id, ws, picked)

    row = await db.q1(
        "insert into plan_requests (id, workspace_id, created_by, from_plan_id, to_plan_id, release) "
        "select %s, %s, %s, %s, %s, %s::jsonb where not exists ("
        "  select 1 from plan_requests where workspace_id = %s and status = 'pending') "
        "returning *",
        f"preq_{tenant_id[-6:]}_{datetime.now().timestamp():.0f}", ws["id"], actor_id,
        (current or {}).get("id") or "starter", target["id"], json.dumps(picked), ws["id"])
    if not row:  # a second tab asked at the same moment: the rule is one pending request
        raise ApiError(409, "Sudah ada permintaan paket yang menunggu konfirmasi tim Pegawai AI.")
    full = await _request_row(row["id"])
    return await _view(full or row)


async def _check_picks(tenant_id: str, ws: dict, picked: dict) -> None:
    """Refuse a release list that names something unknown, already gone, or the owner."""
    owner = ws.get("owner_user_id")
    checks = {
        "bots": ("select id from bots where user_id = %s and deleted_at is null and archived_at is null "
                 "and id = any(%s)", (tenant_id,)),
        "groups": ("select id from groups where user_id = %s and deleted_at is null and archived_at is null "
                   "and id = any(%s)", (tenant_id,)),
        "members": ("select id from users where workspace_id = %s and is_active and id <> %s and id = any(%s)",
                    (ws["id"], owner or "")),
    }
    for kind, (sql, prefix) in checks.items():
        ids = picked.get(kind) or []
        if not ids:
            continue
        rows = await db.q(sql, *prefix, ids)
        if len(rows) != len(ids):
            raise ApiError(400, f"Pilihan {_KIND_WORDS[kind][0]} sudah berubah. Muat ulang halaman lalu coba lagi.")


async def cancel(tenant_id: str, actor_id: str, request_id: str) -> dict:
    """Withdraw the workspace's pending request. The package does not change."""
    ws = await _workspace(tenant_id)
    if not ws:
        raise ApiError(409, "Ruang kerja belum siap. Muat ulang halaman lalu coba lagi.")
    row = await db.q1(
        "update plan_requests set status = 'cancelled', decided_by = %s, decided_at = now() "
        "where id = %s and workspace_id = %s and status = 'pending' returning id",
        actor_id, request_id, ws["id"])
    if not row:
        raise ApiError(404, "Permintaan paket tidak ditemukan atau sudah dijawab tim Pegawai AI.")
    full = await _request_row(request_id)
    return await _view(full or row)


async def platform_list(actor_id: str) -> dict:
    """The platform team's queue: pending requests first, then the latest answers."""
    await require_platform_admin(actor_id)
    rows = await db.q(
        "select r.*, w.name as business, pf.name as from_name, pt.name as to_name "
        "from plan_requests r join workspaces w on w.id = r.workspace_id "
        "join plans pf on pf.id = r.from_plan_id join plans pt on pt.id = r.to_plan_id "
        "order by (r.status = 'pending') desc, r.created_at desc limit 50")
    views = [await _view(r) for r in rows]
    return {"requests": views, "pending": sum(1 for v in views if v["status"] == PENDING)}


async def decide(request_id: str, actor_id: str, approve: bool, note) -> dict:
    """Approve or reject a request. Approval applies the package and the release it carries.
    A rejection keeps the package; its note is what the owner reads."""
    await require_platform_admin(actor_id)
    row = await _request_row(request_id)
    if not row:
        raise ApiError(404, "Permintaan paket tidak ditemukan.")
    if row["status"] != PENDING:
        raise ApiError(409, "Permintaan ini sudah dijawab. Muat ulang halaman.")
    text = " ".join(str(note).split())[:500] if note is not None else ""
    if not approve:
        done = await db.q1(
            "update plan_requests set status = 'rejected', note = %s, decided_by = %s, decided_at = now() "
            "where id = %s and status = 'pending' returning id", text or None, actor_id, request_id)
        if not done:
            raise ApiError(409, "Permintaan ini sudah dijawab. Muat ulang halaman.")
        return await _view(await _request_row(request_id) or row)

    target = await _plan(row["to_plan_id"])
    if not target:
        raise ApiError(409, "Paket tujuan sudah tidak tersedia. Minta pemilik mengajukan ulang.")
    tenant, ws_id, owner = row["tenant_user_id"], row["workspace_id"], row.get("owner_user_id")
    counts = await usage(tenant)
    need = shortfall(counts, target)
    picked = row.get("release") if isinstance(row.get("release"), dict) else {}
    present = await _present(tenant, {"id": ws_id, "owner_user_id": owner}, picked)
    after = {kind: counts[kind] - len(present[kind]) for kind in KINDS}
    still_over = [kind for kind in KINDS if after[kind] > _limits(target)[kind]]
    if still_over:
        raise ApiError(409, _needs_text(target, counts, need) +
                       " Pemakaian bertambah sejak permintaan dibuat; minta pemilik menyesuaikan dulu.",
                       reason="release_required", shortfall=need)

    if present["bots"]:
        await db.ex("update bots set archived_at = now() where user_id = %s and id = any(%s) "
                    "and archived_at is null", tenant, present["bots"])
    if present["groups"]:
        await db.ex("update groups set archived_at = now() where user_id = %s and id = any(%s) "
                    "and archived_at is null", tenant, present["groups"])
    if present["members"]:
        await db.ex("update users set is_active = false, token_version = token_version + 1 "
                    "where workspace_id = %s and id = any(%s) and is_active and id <> %s",
                    ws_id, present["members"], owner or "")
        auth.invalidate_bot_owner()
    await db.ex("update workspaces set plan_id = %s where id = %s", target["id"], ws_id)
    await db.ex("update users set plan_id = %s where workspace_id = %s", target["id"], ws_id)
    from . import engine
    auth.invalidate_user_cache()
    engine.invalidate_plan(tenant)
    done = await db.q1(
        "update plan_requests set status = 'approved', note = %s, decided_by = %s, decided_at = now() "
        "where id = %s and status = 'pending' returning id", text or None, actor_id, request_id)
    if not done:
        raise ApiError(409, "Permintaan ini sudah dijawab. Muat ulang halaman.")
    return await _view(await _request_row(request_id) or row)


async def _present(tenant_id: str, ws: dict, picked: dict) -> dict:
    """Which of the chosen ids still exist and are still active — only those can be released now."""
    out = {}
    for kind in KINDS:
        ids = picked.get(kind) if isinstance(picked.get(kind), list) else []
        if not ids:
            out[kind] = []
            continue
        if kind == "bots":
            rows = await db.q("select id from bots where user_id = %s and deleted_at is null "
                              "and archived_at is null and id = any(%s)", tenant_id, ids)
        elif kind == "groups":
            rows = await db.q("select id from groups where user_id = %s and deleted_at is null "
                              "and archived_at is null and id = any(%s)", tenant_id, ids)
        else:
            rows = await db.q("select id from users where workspace_id = %s and is_active "
                              "and id <> %s and id = any(%s)", ws["id"], ws.get("owner_user_id") or "", ids)
        out[kind] = [r["id"] for r in rows]
    return out


async def archived(tenant_id: str) -> dict:
    """What a downgrade put away (and what was deactivated by hand), with whether room exists to restore it."""
    ws = await _workspace(tenant_id)
    plan = await _current_plan(tenant_id)
    bots = await db.q("select id, name, role, archived_at from bots where user_id = %s and deleted_at is null "
                      "and archived_at is not null order by archived_at desc", tenant_id)
    groups = await db.q("select id, name, archived_at from groups where user_id = %s and deleted_at is null "
                        "and archived_at is not null order by archived_at desc", tenant_id)
    if ws:
        members = await db.q("select id, name, email from users where workspace_id = %s and not is_active "
                             "and id <> %s order by name", ws["id"], ws.get("owner_user_id") or "")
    else:
        members = []
    counts = await usage(tenant_id)
    limits = _limits(plan) if plan else {"bots": 0, "groups": 0, "members": 0}
    return {
        "plan": {"id": (plan or {}).get("id") or "", "name": (plan or {}).get("name") or ""},
        "usage": counts,
        "limits": limits,
        "can": {kind: counts[kind] < limits[kind] for kind in KINDS},
        "bots": [{"id": b["id"], "name": b["name"], "role": b.get("role") or "",
                  "archived_at": _iso(b.get("archived_at"))} for b in bots],
        "groups": [{"id": g["id"], "name": g["name"], "archived_at": _iso(g.get("archived_at"))} for g in groups],
        "members": [{"id": m["id"], "name": m["name"], "email": m.get("email") or ""} for m in members],
    }


async def reactivate(tenant_id: str, actor_id: str, kind: str, item_id: str) -> dict:
    """Bring one archived AI employee, group or member back — only when the package has room for it."""
    if kind not in KINDS or not isinstance(item_id, str) or not item_id:
        raise ApiError(400, "Jenis data tidak dikenal.")
    ws = await _workspace(tenant_id)
    plan = await _current_plan(tenant_id)
    if not plan:
        raise ApiError(409, "Paket ruang kerja belum terbaca. Muat ulang halaman lalu coba lagi.")
    counts = await usage(tenant_id)
    limits = _limits(plan)
    if counts[kind] >= limits[kind]:
        raise ApiError(402, _capacity_message(plan, kind, counts[kind], limits[kind]), upgrade=True,
                       plan=plan["name"], used=counts[kind], limit=limits[kind])

    if kind == "bots":
        row = await db.q1("update bots set archived_at = null where id = %s and user_id = %s "
                          "and deleted_at is null and archived_at is not null returning id, name", item_id, tenant_id)
    elif kind == "groups":
        row = await db.q1("update groups set archived_at = null where id = %s and user_id = %s "
                          "and deleted_at is null and archived_at is not null returning id, name", item_id, tenant_id)
    else:
        if not ws:
            raise ApiError(409, "Ruang kerja belum siap. Muat ulang halaman lalu coba lagi.")
        if item_id == ws.get("owner_user_id"):
            raise ApiError(403, "Pemilik usaha selalu aktif.")
        result = await workspace.set_member_active(tenant_id, item_id, True, actor_id)
        row = {"id": item_id, "name": result["member"]["name"]}
    if not row:
        raise ApiError(404, "Data yang diarsipkan tidak ditemukan. Mungkin sudah dihapus.")
    return {"kind": kind, "item": {"id": row["id"], "name": row["name"]},
            "usage": await usage(tenant_id)}


async def exhausted_message(user_id: str) -> str:
    """The plain sentence a refused run shows when the month's allowance is spent."""
    try:
        period = await costs.period(user_id)
        start = _id_date(period["end"])
    except Exception:  # pragma: no cover - a broken settings row must not turn a quota refusal into a 500
        start = "bulan depan"
    return (f"Jatah pemakaian bulan ini sudah habis. Pegawai AI bisa bekerja lagi mulai {start}, "
            f"atau ajukan naik paket.")
