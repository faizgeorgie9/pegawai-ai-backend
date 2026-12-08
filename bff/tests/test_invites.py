"""Invite links (Undang anggota): create, list, cancel, preview and accept.

An invite is one email, one role, single use, seven days, stored hashed. Pending invites hold a seat, so a
plan cannot be oversold by sending links; employees never see or create them.
"""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient

from bff import auth, db, workspace
from bff.errors import ApiError
from bff.main import app

OWNER = "owner_1"
EMP = "emp_a"
WS = "ws_color"
NOW = datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc)
PLANS = {
    "starter": {"id": "starter", "name": "Starter", "max_bots": 3, "max_groups": 1,
                "max_concurrent_runs": 1, "group_send_token_budget": None, "sort": 1, "monthly_usd": None,
                "max_seats": 3},
    "pro": {"id": "pro", "name": "Pro", "max_bots": 10, "max_groups": 5,
            "max_concurrent_runs": 3, "group_send_token_budget": None, "sort": 2, "monthly_usd": None,
            "max_seats": 10},
}


@pytest.fixture
def anyio_backend():
    return "asyncio"


class Store:
    def __init__(self):
        self.plans = {k: dict(v) for k, v in PLANS.items()}
        self.workspaces = {WS: {"id": WS, "name": "Colorbox", "owner_user_id": OWNER,
                                "tenant_user_id": OWNER, "plan_id": "starter"}}
        self.users = {
            OWNER: {"id": OWNER, "name": "Hendrawan", "email": "owner@colorbox.co.id", "role": "owner",
                    "company": "Colorbox", "plan_id": "starter", "is_active": True, "workspace_id": WS,
                    "must_change_password": False, "created_at": NOW, "salt": "", "password_hash": ""},
            EMP: {"id": EMP, "name": "Siti", "email": "cs@colorbox.co.id", "role": "cs",
                  "company": "Colorbox", "plan_id": "starter", "is_active": True, "workspace_id": WS,
                  "must_change_password": False, "created_at": NOW, "salt": "", "password_hash": ""},
        }
        self.invites: dict[str, dict] = {}
        self.commands = []

    def add_invite(self, *, email, role="member", token="tok-1", status="waiting",
                   accepted_user_id=None, workspace_id=WS) -> dict:
        inv_id = f"inv_{uuid.uuid4().hex[:8]}"
        real_now = datetime.now(timezone.utc)
        row = {"id": inv_id, "workspace_id": workspace_id, "email": email.lower(), "role": role,
               "token_hash": workspace.invite_token_hash(token), "created_by": OWNER,
               "created_at": real_now, "expires_at": real_now + workspace.INVITE_TTL,
               "accepted_at": None, "accepted_user_id": accepted_user_id, "cancelled_at": None}
        if status == "joined":
            row["accepted_at"] = real_now
        elif status == "expired":
            row["expires_at"] = real_now - timedelta(minutes=1)
        elif status == "cancelled":
            row["cancelled_at"] = real_now
        self.invites[inv_id] = row
        return row

    def plan_of(self, uid):
        ws = self.workspaces.get((self.users.get(uid) or {}).get("workspace_id"))
        return self.plans[(ws or {}).get("plan_id") or self.users[uid]["plan_id"]]

    async def q(self, sql, *params):
        s = " ".join(sql.lower().split())
        if s.startswith("select * from workspaces where tenant_user_id = %s"):
            return [w for w in self.workspaces.values() if w["tenant_user_id"] == params[0]]
        if s.startswith("select i.id, i.email, i.role, i.created_at"):
            out = []
            for inv in self.invites.values():
                if inv["workspace_id"] != params[0]:
                    continue
                u = self.users.get(inv.get("accepted_user_id") or "")
                out.append({**inv, "joined_name": (u or {}).get("name", ""),
                            "joined_email": (u or {}).get("email", "")})
            return sorted(out, key=lambda r: r["created_at"], reverse=True)
        raise AssertionError(f"query tidak tertangani: {sql}")

    async def q1(self, sql, *params):
        s = " ".join(sql.lower().split())
        if s.startswith("select * from plans where id = %s"):
            return self.plans.get(params[0])
        if s.startswith("select p.* from users u left join workspaces w"):
            p = self.plan_of(params[0])
            return dict(p) if p else None
        if s.startswith("select 1 as x from users where lower(email) = %s"):
            return {"x": 1} if next((u for u in self.users.values()
                                     if (u["email"] or "").lower() == params[0]), None) else None
        if s.startswith("select id from users where lower(email) = %s"):
            u = next((u for u in self.users.values() if (u["email"] or "").lower() == params[0]), None)
            return {"id": u["id"]} if u else None
        if s.startswith("select count(*)::int as n from users where workspace_id = %s"):
            return {"n": sum(1 for u in self.users.values()
                             if u["workspace_id"] == params[0] and u["is_active"])}
        if s.startswith("select count(*)::int as n from workspace_invites"):
            ws_id, now = params
            return {"n": sum(1 for i in self.invites.values()
                             if i["workspace_id"] == ws_id and i["accepted_at"] is None
                             and i["cancelled_at"] is None and i["expires_at"] > now)}
        if s.startswith("select id from workspace_invites where workspace_id = %s and lower(email)"):
            ws_id, email, now = params
            row = next((i for i in self.invites.values()
                        if i["workspace_id"] == ws_id and i["email"] == email
                        and i["accepted_at"] is None and i["cancelled_at"] is None and i["expires_at"] > now), None)
            return {"id": row["id"]} if row else None
        if s.startswith("insert into workspace_invites"):
            inv_id, ws_id, email, role, token_hash, actor, expires = params
            row = {"id": inv_id, "workspace_id": ws_id, "email": email, "role": role,
                   "token_hash": token_hash, "created_by": actor,
                   "created_at": expires - workspace.INVITE_TTL, "expires_at": expires,
                   "accepted_at": None, "accepted_user_id": None, "cancelled_at": None}
            self.invites[inv_id] = row
            return dict(row)
        if s.startswith("update workspace_invites set cancelled_at"):
            now, inv_id, ws_id, expires_before = params
            row = self.invites.get(inv_id)
            if (row and row["workspace_id"] == ws_id and row["accepted_at"] is None
                    and row["cancelled_at"] is None and row["expires_at"] > expires_before):
                row["cancelled_at"] = now
                return dict(row)
            return None
        if s.startswith("select i.*, w.name as workspace_name"):
            row = next((i for i in self.invites.values() if i["token_hash"] == params[0]), None)
            if not row:
                return None
            ws = self.workspaces[row["workspace_id"]]
            return {**row, "workspace_name": ws["name"], "workspace_plan_id": ws["plan_id"]}
        if s.startswith("update workspace_invites set accepted_at"):
            now, inv_id, expires_before = params
            row = self.invites.get(inv_id)
            if (row and row["accepted_at"] is None and row["cancelled_at"] is None
                    and row["expires_at"] > expires_before):
                row["accepted_at"] = now
                return {"id": inv_id}
            return None
        rows = await self.q(sql, *params)
        return rows[0] if rows else None

    async def ex(self, sql, *params):
        s = " ".join(sql.lower().split())
        self.commands.append((s, params))
        if s.startswith("insert into users"):
            uid, name, email, salt, pw_hash, role, company, plan_id, ws = params
            self.users[uid] = {"id": uid, "name": name, "email": email, "salt": salt,
                               "password_hash": pw_hash, "role": role, "company": company,
                               "plan_id": plan_id, "workspace_id": ws, "is_active": True,
                               "must_change_password": False, "created_at": NOW}
            return
        if s.startswith("update workspace_invites set accepted_user_id"):
            self.invites[params[1]]["accepted_user_id"] = params[0]
            return
        raise AssertionError(f"perintah tidak tertangani: {sql}")


@pytest.fixture
def store(monkeypatch):
    st = Store()

    async def load(payload):
        u = st.users.get(payload.get("sub"))
        if not u:
            raise ApiError(401, "Akun Anda tidak ditemukan. Silakan login kembali.")
        row = dict(u)
        ws = st.workspaces.get(row["workspace_id"])
        row["tenant_id"] = (ws or {}).get("tenant_user_id") or row["id"]
        row["plan_id"] = (st.plans.get((ws or {}).get("plan_id")) or {}).get("id") or row["plan_id"]
        return row

    monkeypatch.setattr(auth, "load_user_for_token", load)
    monkeypatch.setattr(db, "q", st.q)
    monkeypatch.setattr(db, "q1", st.q1)
    monkeypatch.setattr(db, "ex", st.ex)
    return st


def hdr(uid: str) -> dict:
    return {"Authorization": f"Bearer {auth.create_token(uid, f'{uid}@pegawai.ai', 'member', uid)}"}


def client():
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def create(store, email="rina@colorbox.co.id", role="member", plan=None):
    if plan:
        store.workspaces[WS]["plan_id"] = plan
    async with client() as c:
        return await c.post("/api/workspace/invites", json={"email": email, "role": role}, headers=hdr(OWNER))


# ---------- create, list, cancel ----------

@pytest.mark.anyio
async def test_owner_creates_a_single_use_hashed_invite_for_seven_days(store):
    r = await create(store, "Rina@Colorbox.co.id")
    assert r.status_code == 201, r.text
    body = r.json()
    token = body["token"]
    invite = body["invite"]
    assert token and len(token) >= 40
    assert invite["email"] == "rina@colorbox.co.id" and invite["status_label"] == "Menunggu"
    assert invite["role_label"] == "Karyawan"
    expires = datetime.fromisoformat(invite["expires_at"])
    assert abs((expires - (datetime.now(timezone.utc) + workspace.INVITE_TTL)).total_seconds()) < 60

    row = store.invites[invite["id"]]
    assert row["token_hash"] == workspace.invite_token_hash(token)
    assert row["token_hash"] != token  # the database cannot produce a working link
    assert row["email"] == "rina@colorbox.co.id" and row["workspace_id"] == WS


@pytest.mark.anyio
async def test_invite_list_shows_waiting_joined_expired_and_cancelled(store):
    store.add_invite(email="menunggu@colorbox.co.id", token="tok-waiting")
    store.add_invite(email="cs@colorbox.co.id", token="tok-joined", status="joined", accepted_user_id=EMP)
    store.add_invite(email="lewat@colorbox.co.id", token="tok-expired", status="expired")
    store.add_invite(email="batal@colorbox.co.id", token="tok-cancelled", status="cancelled")
    async with client() as c:
        r = await c.get("/api/workspace/invites", headers=hdr(OWNER))
    assert r.status_code == 200, r.text
    rows = {i["email"]: i for i in r.json()["invites"]}
    assert rows["menunggu@colorbox.co.id"]["status_label"] == "Menunggu"
    joined = rows["cs@colorbox.co.id"]
    assert joined["status_label"] == "Sudah bergabung" and joined["joined_name"] == "Siti"
    assert rows["lewat@colorbox.co.id"]["status_label"] == "Kedaluwarsa"
    assert rows["batal@colorbox.co.id"]["status_label"] == "Dibatalkan"


@pytest.mark.anyio
async def test_owner_cancels_a_pending_invite_and_its_link_stops_working(store):
    r = await create(store, "batal@colorbox.co.id")
    invite_id, token = r.json()["invite"]["id"], r.json()["token"]
    async with client() as c:
        cancelled = await c.post(f"/api/workspace/invites/{invite_id}/cancel", headers=hdr(OWNER))
        preview = await c.get(f"/api/invites/{token}")
    assert cancelled.status_code == 200
    assert cancelled.json()["invite"]["status_label"] == "Dibatalkan"
    assert preview.json() == {"ok": False, "reason": "cancelled",
                              "message": "Undangan ini dibatalkan pemilik usaha. Minta tautan baru."}


@pytest.mark.anyio
async def test_employees_never_see_or_create_invites(store):
    async with client() as c:
        listing = await c.get("/api/workspace/invites", headers=hdr(EMP))
        creating = await c.post("/api/workspace/invites",
                                json={"email": "x@colorbox.co.id", "role": "member"}, headers=hdr(EMP))
    for r in (listing, creating):
        assert r.status_code == 403
        assert r.json()["error"] == "Hanya pemilik atau admin usaha yang dapat mengubah bagian ini."


# ---------- seats ----------

@pytest.mark.anyio
async def test_pending_invites_hold_a_seat(store):
    # Starter holds 3 people: the owner and one employee are 2; one waiting invite makes 3.
    first = await create(store, "satu@colorbox.co.id")
    assert first.status_code == 201, first.text
    second = await create(store, "dua@colorbox.co.id")
    assert second.status_code == 402
    assert second.json()["error"] == ("Kursi paket Starter sudah penuh (3 dari 3). "
                                      "Butuh lebih? Hubungi tim Pegawai AI di admin@pegawai.ai.")
    assert second.json()["used"] == 3 and second.json()["upgrade"] is True


@pytest.mark.anyio
async def test_acceptance_rechecks_the_seat_limit(store):
    r = await create(store, "rina@colorbox.co.id")
    token = r.json()["token"]
    # A third person joins directly while the invite waits; accepting it would make four on a three-seat plan.
    store.users["emp_b"] = {"id": "emp_b", "name": "Bimo", "email": "bimo@colorbox.co.id", "role": "marketing",
                            "company": "Colorbox", "plan_id": "starter", "is_active": True,
                            "workspace_id": WS, "must_change_password": False, "created_at": NOW}
    async with client() as c:
        accept = await c.post(f"/api/invites/{token}", json={"name": "Rina", "password": "Rahasia123"})
    assert accept.status_code == 402
    assert accept.json()["used"] == 3 and accept.json()["limit"] == 3
    assert "rina@colorbox.co.id" not in {u["email"] for u in store.users.values()}


# ---------- the join page ----------

@pytest.mark.anyio
async def test_join_preview_names_the_business_and_the_role(store):
    r = await create(store, "rina@colorbox.co.id", role="admin")
    token = r.json()["token"]
    async with client() as c:
        preview = await c.get(f"/api/invites/{token}")
    assert preview.status_code == 200
    inv = preview.json()["invitation"]
    assert inv["business"] == "Colorbox" and inv["role_label"] == "Admin"
    assert inv["email"] == "rina@colorbox.co.id" and inv["email_taken"] is False


@pytest.mark.anyio
@pytest.mark.parametrize("token,reason,message", [
    ("token-ngawur", "invalid", "Tautan undangan tidak berlaku. Minta tautan baru ke pemilik usaha."),
    ("tok-expired", "expired", "Tautan undangan sudah kedaluwarsa. Minta tautan baru ke pemilik usaha."),
    ("tok-cancelled", "cancelled", "Undangan ini dibatalkan pemilik usaha. Minta tautan baru."),
    ("tok-joined", "used", "Tautan undangan ini sudah dipakai. Minta tautan baru ke pemilik usaha."),
])
async def test_join_preview_explains_each_dead_link(store, token, reason, message):
    store.add_invite(email="a@colorbox.co.id", token="tok-expired", status="expired")
    store.add_invite(email="b@colorbox.co.id", token="tok-cancelled", status="cancelled")
    store.add_invite(email="c@colorbox.co.id", token="tok-joined", status="joined", accepted_user_id=EMP)
    async with client() as c:
        preview = await c.get(f"/api/invites/{token}")
    assert preview.json() == {"ok": False, "reason": reason, "message": message}


@pytest.mark.anyio
async def test_accepting_creates_the_invited_account_in_that_workspace_and_signs_it_in(store):
    r = await create(store, "rina@colorbox.co.id")
    token = r.json()["token"]
    async with client() as c:
        accept = await c.post(f"/api/invites/{token}", json={"name": "Rina", "password": "Rahasia123"})
    assert accept.status_code == 200, accept.text
    body = accept.json()
    user = body["user"]
    assert user["email"] == "rina@colorbox.co.id"  # the email comes from the invite, never from the form
    assert user["role"] == "member" and user["workspace_id"] == WS and user["company"] == "Colorbox"
    assert auth.decode_token(body["token"])["sub"] == user["id"]
    created = store.users[user["id"]]
    assert created["workspace_id"] == WS and created["role"] == "member"
    assert auth.verify_password("Rahasia123", created["salt"], created["password_hash"])
    assert store.invites[r.json()["invite"]["id"]]["accepted_user_id"] == user["id"]

    async with client() as c:
        again = await c.post(f"/api/invites/{token}", json={"name": "Rina", "password": "Rahasia123"})
        preview = await c.get(f"/api/invites/{token}")
    assert again.status_code == 400 and again.json()["reason"] == "used"
    assert preview.json()["reason"] == "used"


@pytest.mark.anyio
async def test_an_invited_email_that_already_has_an_account_is_explained_not_merged(store):
    row = store.add_invite(email="cs@colorbox.co.id", token="tok-taken")
    assert row["email"] == "cs@colorbox.co.id"
    async with client() as c:
        preview = await c.get("/api/invites/tok-taken")
        accept = await c.post("/api/invites/tok-taken", json={"name": "Siti", "password": "Rahasia123"})
    assert preview.json()["invitation"]["email_taken"] is True
    assert accept.status_code == 400 and accept.json()["reason"] == "email_taken"
    assert accept.json()["error"] == ("Email ini sudah punya akun. Masuk dengan akun itu; "
                                      "akun tidak bisa digabung otomatis.")
    assert store.users[EMP]["workspace_id"] == WS  # nothing moved, nothing merged


@pytest.mark.anyio
async def test_a_cancelled_or_expired_invite_cannot_be_accepted(store):
    store.add_invite(email="batal@colorbox.co.id", token="tok-cancelled", status="cancelled")
    store.add_invite(email="lewat@colorbox.co.id", token="tok-expired", status="expired")
    async with client() as c:
        cancelled = await c.post("/api/invites/tok-cancelled", json={"name": "B", "password": "Rahasia123"})
        expired = await c.post("/api/invites/tok-expired", json={"name": "L", "password": "Rahasia123"})
    assert cancelled.status_code == 400 and cancelled.json()["reason"] == "cancelled"
    assert expired.status_code == 400 and expired.json()["reason"] == "expired"
