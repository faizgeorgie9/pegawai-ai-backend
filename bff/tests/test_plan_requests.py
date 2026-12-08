"""Package requests ("Permintaan paket"): asking for a package, the platform team's answer, and the release a
downgrade carries (archived AI employees/groups, deactivated members, never the owner).

The store is a small in-memory stand-in for the queries these routes issue (no PostgreSQL), so each test
states exactly what a request creates, what approval applies, and what a normal owner can no longer do.
"""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient

from bff import auth, costs, db, plan_requests, workspace
from bff.errors import ApiError
from bff.main import app

OWNER = "owner_1"          # the workspace's tenant account and owner
PLATFORM = "user_admin"    # admin@pegawai.ai, the platform team
PLATFORM2 = "user_plat2"   # a second platform admin
ADMIN = "user_admin_ws"    # a workspace admin, not the platform team
EMP = "emp_1"
EMP2 = "emp_2"
WS = "ws_1"
NOW = datetime(2026, 12, 9, 9, 0, tzinfo=timezone.utc)

PLANS = {
    "starter": {"id": "starter", "name": "Starter", "max_bots": 3, "max_groups": 1, "max_concurrent_runs": 1,
                "group_send_token_budget": None, "sort": 1, "monthly_usd": None, "max_seats": 3},
    "pro": {"id": "pro", "name": "Pro", "max_bots": 10, "max_groups": 5, "max_concurrent_runs": 3,
            "group_send_token_budget": None, "sort": 2, "monthly_usd": None, "max_seats": 10},
    "bisnis": {"id": "bisnis", "name": "Bisnis", "max_bots": 30, "max_groups": 20, "max_concurrent_runs": 8,
               "group_send_token_budget": None, "sort": 3, "monthly_usd": None, "max_seats": 50},
}


@pytest.fixture(autouse=True)
def platform_team():
    """The one config list: admin@pegawai.ai and the second address below are the platform team."""
    import bff.config as config

    original = config.PLATFORM_ADMIN_EMAILS
    config.PLATFORM_ADMIN_EMAILS = frozenset({"admin@pegawai.ai", "tim2@pegawai.ai"})
    yield
    config.PLATFORM_ADMIN_EMAILS = original


@pytest.fixture
def anyio_backend():
    return "asyncio"


def member(uid, name, email, role="member", active=True, ws=WS):
    return {"id": uid, "name": name, "email": email, "role": role, "company": "Colorbox",
            "plan_id": "bisnis", "is_active": active, "token_version": 0, "workspace_id": ws,
            "must_change_password": False, "created_at": NOW, "salt": "", "password_hash": ""}


class Store:
    def __init__(self):
        self.plans = {k: dict(v) for k, v in PLANS.items()}
        self.workspaces = {WS: {"id": WS, "name": "Colorbox", "owner_user_id": OWNER, "tenant_user_id": OWNER,
                                "plan_id": "bisnis", "created_at": NOW}}
        self.users = {
            OWNER: member(OWNER, "Hendrawan", "owner@colorbox.co.id", "owner"),
            PLATFORM: member(PLATFORM, "Tim Pegawai AI", "admin@pegawai.ai", "admin", ws="ws_platform"),
            PLATFORM2: member(PLATFORM2, "Tim Pegawai AI 2", "tim2@pegawai.ai", "admin", ws="ws_platform"),
            ADMIN: member(ADMIN, "Admin Usaha", "admin@colorbox.co.id", "admin"),
            EMP: member(EMP, "Siti", "cs@colorbox.co.id", "cs"),
            EMP2: member(EMP2, "Bimo", "marketing@colorbox.co.id", "marketing"),
        }
        self.bots = {f"bot{i}": {"id": f"bot{i}", "user_id": OWNER, "name": f"Pegawai {i}", "role": "Writer",
                                 "team": "marketing", "deleted_at": None, "archived_at": None,
                                 "created_at": NOW + timedelta(minutes=i)} for i in range(1, 9)}
        self.groups = {f"g{i}": {"id": uuid.UUID(int=i), "user_id": OWNER, "name": f"Tim {i}", "deleted_at": None,
                                 "archived_at": None, "created_at": NOW + timedelta(minutes=i)} for i in (1, 2)}
        self.members_extra = {}
        self.requests = {}
        self._seq = 0

    # ---- helpers ----
    def plan_of_tenant(self, tenant):
        ws = self.workspaces.get(next((w["id"] for w in self.workspaces.values() if w["tenant_user_id"] == tenant), ""))
        return self.plans[(ws or {}).get("plan_id") or self.users[tenant]["plan_id"]]

    def active_bots(self, tenant):
        return [b for b in self.bots.values() if b["user_id"] == tenant and b["deleted_at"] is None and b["archived_at"] is None]

    def active_groups(self, tenant):
        return [g for g in self.groups.values() if g["user_id"] == tenant and g["deleted_at"] is None and g["archived_at"] is None]

    def active_members(self, ws):
        return [u for u in self.users.values() if u["workspace_id"] == ws and u["is_active"]]

    def request_view(self, r):
        plans = self.plans
        release = {}
        for kind, table in (("bots", self.bots), ("groups", self.groups), ("members", self.users)):
            ids = (r.get("release") or {}).get(kind) or []
            release[kind] = [{"id": i, "name": (table.get(i) or {}).get("name") or i} for i in ids]
        return {"id": r["id"], "status": r["status"], "status_label": plan_requests.STATUS_LABELS[r["status"]],
                "from": {"id": r["from_plan_id"], "name": plans[r["from_plan_id"]]["name"]},
                "to": {"id": r["to_plan_id"], "name": plans[r["to_plan_id"]]["name"]},
                "created_at": r["created_at"].isoformat(), "decided_at": None, "note": r.get("note") or "",
                "release": release, "business": self.workspaces[r["workspace_id"]]["name"]}

    # ---- SQL dispatch ----
    async def q(self, sql, *params):
        s = " ".join(sql.lower().split())
        if s.startswith("select count(*)::int as n from bots"):
            return [{"n": len(self.active_bots(params[0]))}]
        if s.startswith("select count(*)::int as n from groups"):
            return [{"n": len(self.active_groups(params[0]))}]
        if s.startswith("select count(*)::int as n from users where workspace_id = %s and is_active"):
            return [{"n": len(self.active_members(params[0]))}]
        if s.startswith("select count(*)::int as n from users where id = %s and is_active"):
            return [{"n": 1 if self.users[params[0]]["is_active"] else 0}]

        if s.startswith("select * from plans order by sort"):
            return [self.plans[k] for k in sorted(self.plans, key=lambda k: self.plans[k]["sort"])]
        if "from plan_requests r join workspaces w" in s:
            rows = sorted(self.requests.values(), key=lambda r: r["created_at"], reverse=True)[: (params[-1] if params else 50)] \
                if "limit" in s else sorted(self.requests.values(),
                                            key=lambda r: (r["status"] == "pending", r["created_at"]),
                                            reverse=True)
            out = []
            for r in rows:
                out.append({**r, "business": self.workspaces[r["workspace_id"]]["name"],
                            "owner_user_id": self.workspaces[r["workspace_id"]]["owner_user_id"],
                            "tenant_user_id": self.workspaces[r["workspace_id"]]["tenant_user_id"],
                            "from_name": self.plans[r["from_plan_id"]]["name"],
                            "to_name": self.plans[r["to_plan_id"]]["name"]})
            return out

        if s.startswith("select id, name from bots where id = any(%s)"):
            return [{"id": i, "name": self.bots[i]["name"]} for i in params[0] if i in self.bots]
        if s.startswith("select id, name from groups where id = any(%s)"):
            return [{"id": str(self.groups[i]["id"]), "name": self.groups[i]["name"]} for i in params[0] if i in self.groups]
        if s.startswith("select id, name from users where id = any(%s)"):
            return [{"id": i, "name": self.users[i]["name"]} for i in params[0] if i in self.users]

        if s.startswith("select id, name, role from bots where user_id"):
            return [{"id": b["id"], "name": b["name"], "role": b["role"]} for b in self.active_bots(params[0])]
        if s.startswith("select id, name from groups where user_id"):
            return [{"id": str(g["id"]), "name": g["name"]} for g in self.active_groups(params[0])]
        if s.startswith("select id, name, email from users where workspace_id = %s and is_active"):
            return [{"id": u["id"], "name": u["name"], "email": u["email"]}
                    for u in self.active_members(params[0]) if u["id"] != params[1]]

        if s.startswith("select id from bots where user_id") and "id = any(%s)" in s:
            return [{"id": b["id"]} for b in self.active_bots(params[0]) if b["id"] in params[1]]
        if s.startswith("select id from groups where user_id") and "id = any(%s)" in s:
            return [{"id": str(g["id"])} for g in self.active_groups(params[0]) if str(g["id"]) in params[1]]
        if s.startswith("select id from users where workspace_id = %s and is_active and id <> %s"):
            return [{"id": u["id"]} for u in self.active_members(params[0])
                    if u["id"] != params[1] and u["id"] in params[2]]

        if s.startswith("select id, name, role, archived_at from bots"):
            return [{"id": b["id"], "name": b["name"], "role": b["role"], "archived_at": b["archived_at"]}
                    for b in self.bots.values() if b["user_id"] == params[0] and b["archived_at"]]
        if s.startswith("select id, name, archived_at from groups"):
            return [{"id": str(g["id"]), "name": g["name"], "archived_at": g["archived_at"]}
                    for g in self.groups.values() if g["user_id"] == params[0] and g["archived_at"]]
        if s.startswith("select id, name, email from users where workspace_id = %s and not is_active"):
            return [{"id": u["id"], "name": u["name"], "email": u["email"]}
                    for u in self.users.values() if u["workspace_id"] == params[0] and not u["is_active"]
                    and u["id"] != params[1]]
        raise AssertionError(f"query tidak tertangani: {sql}")

    async def q1(self, sql, *params):
        s = " ".join(sql.lower().split())
        if s.startswith("select count(*)"):
            return (await self.q(sql, *params))[0]
        if s.startswith("select email from users where id = %s"):
            return {"email": self.users[params[0]]["email"]}
        if s.startswith("select * from plans where id = %s"):
            return self.plans.get(params[0])
        if s.startswith("select p.* from users u left join workspaces w"):
            return self.plan_of_tenant(params[0])
        if s.startswith("select * from workspaces where tenant_user_id = %s"):
            return next((w for w in self.workspaces.values() if w["tenant_user_id"] == params[0]), None)
        if s.startswith("select id from plan_requests where workspace_id = %s and status = 'pending'"):
            return next(({"id": r["id"]} for r in self.requests.values()
                         if r["workspace_id"] == params[0] and r["status"] == "pending"), None)
        if s.startswith("insert into plan_requests"):
            self._seq += 1
            rid = f"preq_{self._seq}"
            row = {"id": rid, "workspace_id": params[1], "created_by": params[2], "from_plan_id": params[3],
                   "to_plan_id": params[4], "release": __import__("json").loads(params[5]), "status": "pending",
                   "note": None, "decided_by": None, "decided_at": None, "created_at": NOW + timedelta(minutes=self._seq)}
            self.requests[rid] = row
            return dict(row)
        if s.startswith("select r.*, w.name as business, w.owner_user_id"):
            r = self.requests[params[0]]
            return {**r, "business": self.workspaces[r["workspace_id"]]["name"],
                    "owner_user_id": self.workspaces[r["workspace_id"]]["owner_user_id"],
                    "tenant_user_id": self.workspaces[r["workspace_id"]]["tenant_user_id"],
                    "from_name": self.plans[r["from_plan_id"]]["name"], "to_name": self.plans[r["to_plan_id"]]["name"]}
        if s.startswith("update plan_requests set status"):
            rid = params[1] if "where id = %s and workspace_id" in s else params[2]
            r = self.requests.get(rid)
            if not r or r["status"] != "pending":
                return None
            r["status"] = "approved" if "status = 'approved'" in s else "rejected" if "status = 'rejected'" in s else "cancelled"
            r["note"], r["decided_by"], r["decided_at"] = params[0], params[1], NOW
            return {"id": r["id"]}
        if s.startswith("select id, name, email, role, is_active, must_change_password, created_at from users where id = %s and workspace_id"):
            u = self.users.get(params[0])
            return u if u and u["workspace_id"] == params[1] else None
        if s.startswith("update users set is_active = true"):
            u = self.users[params[0]]
            u["is_active"], u["token_version"] = True, u["token_version"] + 1
            return u
        if s.startswith("update bots set archived_at = null"):
            b = self.bots.get(params[0])
            if not b or b["user_id"] != params[1] or not b["archived_at"]:
                return None
            b["archived_at"] = None
            return {"id": b["id"], "name": b["name"]}
        if s.startswith("update groups set archived_at = null"):
            g = next((g for g in self.groups.values() if str(g["id"]) == params[0]), None)
            if not g or g["user_id"] != params[1] or not g["archived_at"]:
                return None
            g["archived_at"] = None
            return {"id": str(g["id"]), "name": g["name"]}
        raise AssertionError(f"query tidak tertangani: {sql}")

    async def ex(self, sql, *params):
        s = " ".join(sql.lower().split())
        if s.startswith("update bots set archived_at = now()"):
            for b in self.bots.values():
                if b["user_id"] == params[0] and b["id"] in params[1] and not b["archived_at"]:
                    b["archived_at"] = NOW
            return
        if s.startswith("update groups set archived_at = now()"):
            for g in self.groups.values():
                if g["user_id"] == params[0] and str(g["id"]) in params[1] and not g["archived_at"]:
                    g["archived_at"] = NOW
            return
        if s.startswith("update users set is_active = false"):
            for u in self.users.values():
                if u["workspace_id"] == params[0] and u["id"] in params[1] and u["id"] != params[2] and u["is_active"]:
                    u["is_active"], u["token_version"] = False, u["token_version"] + 1
            return
        if s.startswith("update workspaces set plan_id"):
            self.workspaces[params[1]]["plan_id"] = params[0]
            return
        if s.startswith("update users set plan_id"):
            for u in self.users.values():
                if u["workspace_id"] == params[1]:
                    u["plan_id"] = params[0]
            return
        raise AssertionError(f"query tidak tertangani: {sql}")


@pytest.fixture
def store(monkeypatch):
    s = Store()

    async def load(payload):
        u = dict(s.users[payload["sub"]])
        u["tenant_id"] = OWNER
        return u

    monkeypatch.setattr(auth, "load_user_for_token", load)
    for name in ("q", "q1", "ex"):
        monkeypatch.setattr(db, name, getattr(s, name))
    return s


def client():
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://bff")


def hdr(actor_id):
    return {"Authorization": f"Bearer {auth.create_token(actor_id, 'x@y.co', 'member', 'X')}"}


async def create(s, actor, plan_id, release=None):
    async with client() as c:
        return await c.post("/api/plan/requests", json={"plan_id": plan_id, "release": release or {}},
                            headers=hdr(actor))


async def decide(s, actor, rid, approve=True, note=""):
    verb = "approve" if approve else "reject"
    async with client() as c:
        return await c.post(f"/api/platform/plan-requests/{rid}/{verb}", json={"note": note}, headers=hdr(actor))


# ---------- asking ----------

@pytest.mark.anyio
async def test_owner_creates_one_pending_request(store):
    store.workspaces[WS]["plan_id"] = "bisnis"
    r = await create(store, OWNER, "pro")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "pending" and body["status_label"] == "Menunggu konfirmasi tim Pegawai AI"
    assert body["from"] == {"id": "bisnis", "name": "Bisnis"} and body["to"] == {"id": "pro", "name": "Pro"}

    again = await create(store, OWNER, "starter")
    assert again.status_code == 409
    assert "menunggu konfirmasi" in again.json()["error"]
    assert len(store.requests) == 1


@pytest.mark.anyio
async def test_owner_cancels_pending_request(store):
    store.workspaces[WS]["plan_id"] = "bisnis"
    rid = (await create(store, OWNER, "pro")).json()["id"]
    async with client() as c:
        r = await c.post(f"/api/plan/requests/{rid}/cancel", headers=hdr(OWNER))
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    # A cancelled request frees the slot for a new one.
    assert (await create(store, OWNER, "pro")).status_code == 201


@pytest.mark.anyio
async def test_owner_options_show_packages_usage_and_pending(store):
    store.workspaces[WS]["plan_id"] = "bisnis"
    rid = (await create(store, OWNER, "pro")).json()["id"]
    async with client() as c:
        r = await c.get("/api/plan/options", headers=hdr(OWNER))
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["plan"] == {"id": "bisnis", "name": "Bisnis"}
    assert [p["id"] for p in d["plans"]] == ["starter", "pro", "bisnis"]
    assert [p["max_seats"] for p in d["plans"]] == [3, 10, 50]  # the package's own seat count
    assert d["usage"] == {"bots": 8, "groups": 2, "members": 4}  # owner, admin, two employees
    assert d["pending"]["id"] == rid
    assert {b["id"] for b in d["items"]["bots"]} == set(store.bots)


# ---------- a downgrade must fit first ----------

@pytest.mark.anyio
async def test_downgrade_without_enough_release_is_refused_with_counts(store):
    store.workspaces[WS]["plan_id"] = "bisnis"
    r = await create(store, OWNER, "starter", {"bots": ["bot1"], "groups": []})
    assert r.status_code == 400, r.text
    body = r.json()
    assert body["reason"] == "release_required"
    # Both sides of the numbers: the package's limits and what is really used.
    assert body["shortfall"] == {
        "bots": {"used": 8, "limit": 3, "release": 5},
        "groups": {"used": 2, "limit": 1, "release": 1},
        "members": {"used": 4, "limit": 3, "release": 1},
    }
    assert "8 pegawai AI" in body["error"] and "3 pegawai AI" in body["error"]
    assert not store.requests


@pytest.mark.anyio
async def test_cannot_release_the_owner(store):
    store.workspaces[WS]["plan_id"] = "bisnis"
    r = await create(store, OWNER, "starter",
                     {"bots": ["bot1", "bot2", "bot3", "bot4", "bot5"], "groups": [str(store.groups["g1"]["id"])],
                      "members": [OWNER, EMP]})
    assert r.status_code == 400
    assert "sudah berubah" in r.json()["error"]
    assert store.users[OWNER]["is_active"] is True


# ---------- the platform team answers ----------

@pytest.mark.anyio
async def test_non_platform_admin_cannot_approve(store):
    store.workspaces[WS]["plan_id"] = "bisnis"
    rid = (await create(store, OWNER, "pro")).json()["id"]
    r = await decide(store, ADMIN, rid)
    assert r.status_code == 403
    assert store.workspaces[WS]["plan_id"] == "bisnis"
    async with client() as c:
        q = await c.get("/api/platform/plan-requests", headers=hdr(OWNER))
    assert q.status_code == 403


@pytest.mark.anyio
async def test_platform_team_sees_business_from_and_to(store):
    store.workspaces[WS]["plan_id"] = "bisnis"
    await create(store, OWNER, "pro")
    async with client() as c:
        r = await c.get("/api/platform/plan-requests", headers=hdr(PLATFORM))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["pending"] == 1
    row = body["requests"][0]
    assert row["business"] == "Colorbox"
    assert row["from"]["name"] == "Bisnis" and row["to"]["name"] == "Pro"


@pytest.mark.anyio
async def test_approval_applies_plan_and_archives_the_release(store):
    store.workspaces[WS]["plan_id"] = "bisnis"
    r = await create(store, OWNER, "starter", {
        "bots": ["bot1", "bot2", "bot3", "bot4", "bot5"],
        "groups": [str(store.groups["g1"]["id"])],
        "members": [EMP],
    })
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    done = await decide(store, PLATFORM, rid)
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "approved"
    assert store.workspaces[WS]["plan_id"] == "starter"
    assert all(store.users[u]["plan_id"] == "starter" for u in (OWNER, EMP))
    # Archived, not deleted: rows, memory and history stay; they stop counting and stop working.
    assert all(store.bots[b]["archived_at"] is not None for b in ("bot1", "bot2", "bot3", "bot4", "bot5"))
    assert store.bots["bot6"]["archived_at"] is None
    assert store.groups["g1"]["archived_at"] is not None and store.groups["g2"]["archived_at"] is None
    assert store.users[EMP]["is_active"] is False
    assert store.users[OWNER]["is_active"] is True and store.users[ADMIN]["is_active"] is True


@pytest.mark.anyio
async def test_rejection_keeps_plan_and_carries_the_note(store):
    store.workspaces[WS]["plan_id"] = "bisnis"
    rid = (await create(store, OWNER, "pro")).json()["id"]
    r = await decide(store, PLATFORM, rid, approve=False, note="  Pembayaran belum masuk.  ")
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    assert r.json()["note"] == "Pembayaran belum masuk."
    assert store.workspaces[WS]["plan_id"] == "bisnis"
    async with client() as c:
        mine = await c.get("/api/plan/options", headers=hdr(OWNER))
    assert mine.json()["requests"][0]["note"] == "Pembayaran belum masuk."


@pytest.mark.anyio
async def test_direct_plan_switch_no_longer_works_for_an_owner(store):
    async with client() as c:
        r = await c.put("/api/me/plan", json={"plan_id": "pro"}, headers=hdr(OWNER))
    assert r.status_code == 403
    assert "ajukan" in r.json()["error"].lower()
    assert store.workspaces[WS]["plan_id"] == "bisnis"
    # The platform team passes the same gate the route uses.
    await plan_requests.require_platform_admin(PLATFORM)
    assert store.workspaces[WS]["plan_id"] == "bisnis"


# ---------- archived things and room to activate them again ----------

@pytest.mark.anyio
async def test_reactivation_respects_capacity(store):
    store.workspaces[WS]["plan_id"] = "starter"
    for bid in ("bot4", "bot5", "bot6", "bot7", "bot8"):
        store.bots[bid]["archived_at"] = NOW  # 3 active (bot1..bot3), the package's whole allowance
    async with client() as c:
        full = await c.post("/api/workspace/archive/bots/bot4/reactivate", headers=hdr(OWNER))
    assert full.status_code == 402
    assert "sudah memuat 3 pegawai AI" in full.json()["error"]
    assert store.bots["bot4"]["archived_at"] is not None

    store.workspaces[WS]["plan_id"] = "pro"  # room again
    async with client() as c:
        ok = await c.post("/api/workspace/archive/bots/bot4/reactivate", headers=hdr(OWNER))
    assert ok.status_code == 200, ok.text
    assert store.bots["bot4"]["archived_at"] is None
    assert ok.json()["usage"]["bots"] == 4


@pytest.mark.anyio
async def test_archive_list_shows_what_a_downgrade_put_away(store):
    store.workspaces[WS]["plan_id"] = "pro"
    store.bots["bot1"]["archived_at"] = NOW
    store.groups["g1"]["archived_at"] = NOW
    store.users[EMP]["is_active"] = False
    async with client() as c:
        r = await c.get("/api/workspace/archive", headers=hdr(OWNER))
    assert r.status_code == 200, r.text
    d = r.json()
    assert [b["id"] for b in d["bots"]] == ["bot1"]
    assert [g["name"] for g in d["groups"]] == ["Tim 1"]
    assert [m["id"] for m in d["members"]] == [EMP]
    assert d["can"] == {"bots": True, "groups": True, "members": True}


# ---------- the monthly allowance ----------

@pytest.mark.anyio
async def test_exhausted_quota_message_names_next_month(monkeypatch):
    async def period(_uid):
        return {"start": datetime(2026, 12, 1), "end": datetime(2027, 1, 1), "now": NOW, "tz": "Asia/Jakarta"}

    monkeypatch.setattr(costs, "period", period)
    msg = await plan_requests.exhausted_message(OWNER)
    assert msg == ("Jatah pemakaian bulan ini sudah habis. Pegawai AI bisa bekerja lagi mulai "
                   "1 Januari 2027, atau ajukan naik paket.")


# ---------- employees stay out ----------

@pytest.mark.anyio
async def test_employee_cannot_ask_or_cancel_a_package(monkeypatch):
    async def no_db(*_a, **_k):
        raise AssertionError("penolakan harus terjadi sebelum menyentuh database")

    async def load(_payload):
        return {"id": EMP, "name": "Siti", "email": "cs@colorbox.co.id", "role": "cs", "is_active": True,
                "tenant_id": OWNER, "workspace_id": WS, "must_change_password": False}

    monkeypatch.setattr(auth, "load_user_for_token", load)

    monkeypatch.setattr(db, "q", no_db)
    monkeypatch.setattr(db, "q1", no_db)
    monkeypatch.setattr(db, "ex", no_db)
    async with client() as c:
        for method, path, body in (
            ("get", "/api/plan/options", None),
            ("post", "/api/plan/requests", {"plan_id": "pro"}),
            ("post", "/api/plan/requests/preq_1/cancel", None),
            ("get", "/api/workspace/archive", None),
        ):
            r = await c.request(method.upper(), path, json=body, headers=hdr(EMP))
            assert r.status_code == 403, (path, r.status_code, r.text)
    assert workspace.is_admin("cs") is False
    assert isinstance(ApiError(403, "x"), Exception)


@pytest.mark.anyio
async def test_a_new_run_is_refused_with_the_plain_quota_sentence(monkeypatch):
    """The engine's quota gate carries the sentence and the upgrade flag the chat screen needs."""
    from bff import engine

    async def plan(_uid):
        return {"monthly_usd": 15, "max_concurrent_runs": 3}

    async def month(_uid, _limit):
        return {"state": "exceeded"}

    async def message(_uid):
        return "Jatah pemakaian bulan ini sudah habis. Pegawai AI bisa bekerja lagi mulai 1 Januari 2027, atau ajukan naik paket."

    monkeypatch.setattr(engine, "get_plan", plan)
    monkeypatch.setattr(engine.costs, "month", month)
    monkeypatch.setattr(engine.plan_requests, "exhausted_message", message)
    with pytest.raises(ApiError) as caught:
        await engine.check_quota(OWNER)
    assert caught.value.status == 402
    assert caught.value.extra.get("upgrade") is True
    assert caught.value.message.startswith("Jatah pemakaian bulan ini sudah habis.")
