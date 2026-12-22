"""Workspace ("kantor"): one business shares its AI employees and data, with least privilege for employees.

The fixture is a small in-memory stand-in for the queries these routes issue (no PostgreSQL), so each test
states exactly what an employee may and may not do, and which tenant a request is scoped to.
"""
import uuid
from datetime import datetime, timezone

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from bff import auth, bots, costs, db, engine, groups, hermes, workspace
from bff.engine import hub
from bff.errors import ApiError
from bff.main import app

OWNER = "owner_1"   # the workspace's owner: its tenant account, which holds the data
EMP_A = "emp_a"     # employee (role cs)
EMP_B = "emp_b"     # another employee
OUTSIDER = "other_1"  # owner of a different business
WS = "ws_color"
WS_OTHER = "ws_other"

PLANS = {
    "starter": {"id": "starter", "name": "Starter", "max_bots": 3, "max_groups": 1, "max_concurrent_runs": 1,
                "group_send_token_budget": None, "sort": 1, "monthly_usd": None, "max_seats": 3},
    "pro": {"id": "pro", "name": "Pro", "max_bots": 10, "max_groups": 5, "max_concurrent_runs": 3,
            "group_send_token_budget": None, "sort": 2, "monthly_usd": None, "max_seats": 10},
}
NOW = datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc)


@pytest.fixture
def anyio_backend():
    return "asyncio"


class Store:
    def __init__(self):
        self.plans = {k: dict(v) for k, v in PLANS.items()}
        self.workspaces = {
            WS: {"id": WS, "name": "Colorbox", "owner_user_id": OWNER, "tenant_user_id": OWNER, "plan_id": "starter"},
            WS_OTHER: {"id": WS_OTHER, "name": "Toko Lain", "owner_user_id": OUTSIDER,
                       "tenant_user_id": OUTSIDER, "plan_id": "pro"},
        }
        self.users = {
            OWNER: {"id": OWNER, "name": "Hendrawan", "email": "owner@colorbox.co.id", "role": "owner",
                    "company": "Colorbox", "plan_id": "starter", "is_active": True, "token_version": 0,
                    "workspace_id": WS, "must_change_password": False, "created_at": NOW, "salt": "", "password_hash": ""},
            EMP_A: {"id": EMP_A, "name": "Siti", "email": "cs@colorbox.co.id", "role": "cs", "company": "Colorbox",
                    "plan_id": "starter", "is_active": True, "token_version": 0, "workspace_id": WS,
                    "must_change_password": False, "created_at": NOW, "salt": "", "password_hash": ""},
            EMP_B: {"id": EMP_B, "name": "Bimo", "email": "marketing@colorbox.co.id", "role": "marketing",
                    "company": "Colorbox", "plan_id": "starter", "is_active": True, "token_version": 0,
                    "workspace_id": WS, "must_change_password": False, "created_at": NOW, "salt": "", "password_hash": ""},
            OUTSIDER: {"id": OUTSIDER, "name": "Pemilik Lain", "email": "pemilik@tokolain.co.id", "role": "owner",
                       "company": "Toko Lain", "plan_id": "pro", "is_active": True, "token_version": 0,
                       "workspace_id": WS_OTHER, "must_change_password": False, "created_at": NOW,
                       "salt": "", "password_hash": ""},
        }
        self.bots = {
            "rian": {"id": "rian", "user_id": OWNER, "name": "Rian", "role": "Copywriting Specialist",
                     "team": "marketing", "color": "amber", "builtin": False, "template": None, "persona": None,
                     "template_code": None},
            "diana": {"id": "diana", "user_id": OWNER, "name": "Diana", "role": "Creative Director",
                      "team": "marketing", "color": "teal", "builtin": False, "template": None, "persona": None,
                      "template_code": None},
            "asing": {"id": "asing", "user_id": OUTSIDER, "name": "Asing", "role": "Writer", "team": "marketing",
                      "color": "sky", "builtin": False, "template": None, "persona": None, "template_code": None},
        }
        self.sessions = {
            "web-a": {"session_id": "web-a", "user_id": OWNER, "bot_id": "rian", "created_by": EMP_A},
            "web-b": {"session_id": "web-b", "user_id": OWNER, "bot_id": "rian", "created_by": EMP_B},
            "web-o": {"session_id": "web-o", "user_id": OWNER, "bot_id": "rian", "created_by": None},
        }
        self.groups = {
            "g1": {"id": uuid.UUID(int=1), "user_id": OWNER, "name": "Promo", "created_at": NOW, "deleted_at": None},
            "g2": {"id": uuid.UUID(int=2), "user_id": OWNER, "name": "Internal", "created_at": NOW, "deleted_at": None},
        }
        self.group_bots = {"g1": [("rian", 0), ("diana", 1)], "g2": [("rian", 0), ("diana", 1)]}
        self.group_humans = {"g1": [OWNER, EMP_A], "g2": [OWNER, EMP_B]}
        self.messages = {}
        self.inserts = []

    # ---- SQL dispatch ----
    def plan_of(self, uid):
        ws = self.workspaces.get(self.users[uid]["workspace_id"])
        return self.plans[(ws or {}).get("plan_id") or self.users[uid]["plan_id"]]

    def gkey(self, gid):
        """The dict key of a group row, by uuid or by its string form."""
        return next((k for k, v in self.groups.items() if str(v["id"]) == str(gid)), None)

    async def q(self, sql, *params):
        s = " ".join(sql.lower().split())
        if "select * from workspaces where tenant_user_id = %s" in s:
            return [w for w in self.workspaces.values() if w["tenant_user_id"] == params[0]]
        if s.startswith("select p.* from users u left join workspaces w"):
            p = self.plan_of(params[0])
            return [p] if p else []
        if s.startswith("select * from bots where user_id = %s and deleted_at is null"):
            return [b for b in self.bots.values() if b["user_id"] == params[0]]
        if s.startswith("select * from bots where id = %s and user_id = %s"):
            b = self.bots.get(params[0])
            return [b] if b and b["user_id"] == params[1] else []
        if s.startswith("select 1 as x from chat_sessions"):
            sid, uid, bot = params[0], params[1], params[2]
            row = self.sessions.get(sid)
            ok = bool(row and row["user_id"] == uid and row["bot_id"] == bot)
            if "created_by = %s" in s:
                ok = ok and row["created_by"] == params[3]
            return [{"x": 1}] if ok else []
        if s.startswith("select session_id from chat_sessions where user_id = %s and bot_id = %s"):
            rows = [r for r in self.sessions.values() if r["user_id"] == params[0] and r["bot_id"] == params[1]]
            if "created_by = %s" in s:
                rows = [r for r in rows if r["created_by"] == params[2]]
            return [{"session_id": r["session_id"]} for r in rows if r["session_id"] in params[-1]]
        if s.startswith("select count(*)::int as n from bots"):
            return [{"n": sum(1 for b in self.bots.values() if b["user_id"] == params[0])}]
        if s.startswith("select count(*)::int as n from users where workspace_id = %s"):
            return [{"n": sum(1 for u in self.users.values()
                              if u["workspace_id"] == params[0] and u["is_active"])}]
        if s.startswith("select count(*)::int as n from groups"):
            return [{"n": sum(1 for g in self.groups.values() if g["user_id"] == params[0])}]
        if s.startswith("select id, name, email, role, is_active, must_change_password, created_at from users "
                        "where workspace_id = %s"):
            rows = [u for u in self.users.values() if u["workspace_id"] == params[0]]
            return sorted(rows, key=lambda u: (u["id"] != params[1], not u["is_active"], u["id"]))
        if s.startswith("select 1 as x from users where lower(email) = %s"):
            return [{"x": 1}] if any((u["email"] or "").lower() == params[0] for u in self.users.values()) else []
        if s.startswith("select id, name, email, role, is_active, must_change_password, created_at from users "
                        "where id = %s and workspace_id = %s"):
            u = self.users.get(params[0])
            return [u] if u and u["workspace_id"] == params[1] else []
        if s.startswith("select id, name, email, role, company, plan_id, created_at, is_active, must_change_password, "
                        "workspace_id"):
            u = self.users.get(params[0])
            return [u] if u else []
        if s.startswith("select id, name from users where id = %s"):
            u = self.users.get(params[0])
            return [{"id": u["id"], "name": u["name"]}] if u else []
        if s.startswith("select name from users where id = %s"):
            u = self.users.get(params[0])
            return [{"name": u["name"]}] if u else []
        if s.startswith("select id, salt, password_hash from users where id = %s"):
            u = self.users.get(params[0])
            return [u] if u else []
        if s.startswith("select * from groups g where"):
            out = []
            for g in self.groups.values():
                key = self.gkey(g["id"])
                if g["user_id"] == params[0] and params[1] in self.group_humans.get(key, []):
                    out.append(g)
            return sorted(out, key=lambda g: g["created_at"])
        if s.startswith("select * from groups where user_id = %s and deleted_at is null"):
            return sorted((g for g in self.groups.values() if g["user_id"] == params[0]),
                          key=lambda g: g["created_at"])
        if s.startswith("select * from groups where id = %s and user_id = %s"):
            return [g for g in self.groups.values()
                    if str(g["id"]) == str(params[0]) and g["user_id"] == params[1]]
        if s.startswith("select 1 as x from group_human_members where group_id = %s and user_id = %s"):
            key = self.gkey(params[0])
            return [{"x": 1}] if key and params[1] in self.group_humans.get(key, []) else []
        if s.startswith("select h.user_id as id, u.name, u.role from group_human_members"):
            key = self.gkey(params[0])
            out = []
            for uid in self.group_humans.get(key, []):
                u = self.users.get(uid)
                if u and u["is_active"]:
                    out.append({"id": uid, "name": u["name"], "role": u["role"]})
            return sorted(out, key=lambda h: h["name"])
        if s.startswith("select gm.bot_id, gm.position"):
            key = self.gkey(params[0])
            out = []
            for bid, pos in self.group_bots.get(key, []):
                b = self.bots[bid]
                out.append({"bot_id": bid, "position": pos, "name": b["name"], "role": b["role"],
                            "team": b["team"], "color": b["color"]})
            return out
        if s.startswith("select user_id from groups where id = %s"):
            return [g for g in self.groups.values() if str(g["id"]) == str(params[0])]
        if s.startswith("select id from users where workspace_id = %s and is_active and id = any"):
            return [{"id": uid} for uid in params[1] if self.users.get(uid)
                    and self.users[uid]["workspace_id"] == params[0] and self.users[uid]["is_active"]]
        if "whatsapp_handovers" in s:
            return []
        if s.startswith("select r.id, r.bot_id") or s.startswith("select * from runs") or s.startswith("select * from artifacts"):
            return []
        raise AssertionError(f"query tidak tertangani: {sql}")

    async def q1(self, sql, *params):
        s = " ".join(sql.lower().split())
        if s.startswith("insert into group_messages"):
            gid, author, bot_id, text, run_id, send_id, kb_items, sender_id, sender_name = params
            mid = len(self.messages) + 1
            self.messages[mid] = {"id": mid, "group_id": gid, "author": author, "bot_id": bot_id, "text": text,
                                  "run_id": run_id, "created_at": NOW, "sender_id": sender_id,
                                  "sender_name": sender_name}
            return dict(self.messages[mid])
        if s.startswith("update users set is_active"):
            u = self.users[params[0]]
            u["is_active"] = "true" in s
            u["token_version"] += 1
            return dict(u)
        rows = await self.q(sql, *params)
        return rows[0] if rows else None

    async def ex(self, sql, *params):
        s = " ".join(sql.lower().split())
        self.inserts.append((s, params))
        if s.startswith("update users set salt"):
            u = self.users[params[2]]
            u["salt"], u["password_hash"], u["must_change_password"] = params[0], params[1], False
            return
        if s.startswith("insert into chat_sessions"):
            sids, uid, bot_id, created_by = params
            for sid in sids if isinstance(sids, list) else [sids]:
                self.sessions.setdefault(sid, {"session_id": sid, "user_id": uid, "bot_id": bot_id,
                                               "created_by": created_by})
            return
        if s.startswith("update groups set name"):
            return
        if s.startswith("insert into group_human_members") or s.startswith("delete from group_human_members"):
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


# ---------- least privilege ----------

FORBIDDEN = [
    ("post", "/api/bots", {"name": "Baru", "role": "Writer", "team": "marketing"}),
    ("patch", "/api/bots/rian", {"name": "Ubah"}),
    ("delete", "/api/bots/rian", None),
    ("put", "/api/agents/rian/skills", {"name": "web", "enabled": True}),
    ("post", "/api/agents/rian/skill-files", {"name": "promo", "content": "# x"}),
    ("put", "/api/agents/rian/skill-files/promo", {"content": "# x"}),
    ("delete", "/api/agents/rian/skill-files/promo", None),
    ("post", "/api/schedules", {"title": "Harian", "prompt": "Halo", "days": [1], "time": "09:00", "bot_id": "rian"}),
    ("post", f"/api/schedules/{uuid.UUID(int=9)}/pause", None),
    ("delete", f"/api/schedules/{uuid.UUID(int=9)}", None),
    ("post", "/api/kb/links", {"url": "https://colorbox.co.id/promo"}),
    ("delete", "/api/kb/items/1", None),
    ("post", "/api/kb/items/1/refresh", None),
    ("post", "/api/connections/google/start", None),
    ("delete", "/api/connections/google", None),
    ("post", "/api/connections/gdrive/import", {"ids": ["a"]}),
    ("post", "/api/apps/drive/connect", None),
    ("post", "/api/agents/rian/telegram/start", None),
    ("put", "/api/agents/rian/telegram/allowed", {"users": []}),
    ("delete", "/api/agents/rian/telegram", None),
    ("put", "/api/business-profile", {"values": {"brand": "x"}}),
    ("post", "/api/groups", {"name": "Tim", "bot_ids": ["rian", "diana"]}),
    ("patch", f"/api/groups/{uuid.UUID(int=1)}", {"name": "Tim"}),
    ("delete", f"/api/groups/{uuid.UUID(int=1)}", None),
    ("patch", f"/api/workspace/members/{EMP_B}", {"is_active": False}),
    ("get", "/api/workspace", None),
    ("post", "/api/tasks", {"title": "Tugas"}),
    ("put", "/api/me/plan", {"plan_id": "pro"}),
    ("patch", "/api/bots/rian/permissions", {"tools": []}),
    ("post", "/api/evaluations", {"title": "Uji"}),
]


@pytest.mark.anyio
@pytest.mark.parametrize("method,path,body", FORBIDDEN, ids=[f"{m} {p}" for m, p, _ in FORBIDDEN])
async def test_employee_cannot_change_the_workspace(store, monkeypatch, method, path, body):
    """Every workspace-changing family refuses an employee with one plain Indonesian sentence, before any work."""
    async def no_db(*_a, **_k):
        raise AssertionError("penolakan harus terjadi sebelum menyentuh database")

    monkeypatch.setattr(db, "q", no_db)
    monkeypatch.setattr(db, "q1", no_db)
    monkeypatch.setattr(db, "ex", no_db)
    async with client() as c:
        r = await c.request(method.upper(), path, json=body, headers=hdr(EMP_A))
    assert r.status_code == 403, (path, r.status_code, r.text)
    assert r.json()["error"] in (
        "Hanya pemilik atau admin usaha yang dapat mengubah bagian ini.",
        "Hanya pemilik atau admin yang boleh mengubah Profil Bisnis.",
    )


@pytest.mark.anyio
async def test_employee_reads_the_owners_ai_employees(store):
    """The point of the workspace: cs@colorbox.co.id sees the business's AI employees, not an empty account."""
    async with client() as c:
        r = await c.get("/api/bots", headers=hdr(EMP_A))
    assert r.status_code == 200, r.text
    assert {b["id"] for b in r.json()} == {"rian", "diana"}


@pytest.mark.anyio
async def test_another_workspace_stays_404(store):
    async with client() as c:
        r = await c.get("/api/bots/asing", headers=hdr(EMP_A))
    assert r.status_code == 404 and r.json() == {"error": "Bot tidak ditemukan"}


@pytest.mark.anyio
async def test_employee_may_chat_read_results_check_usage_and_handle_customers(store, monkeypatch):
    """What an employee may do: chat, see results, see usage, take over a customer conversation."""
    async def plan(_uid):
        return {**PLANS["starter"], "monthly_usd": None}

    async def month(_uid, _limit):
        return {"cost": {}, "limit": None, "remaining": None, "percent": 0, "state": "ok", "basis": "actual"}

    async def chat_turn(*_a, **_k):
        return {"id": "r1", "status": "running"}, []

    async def no_sessions(_bot, _method, _path, **_k):
        return httpx.Response(200, json={"data": []})

    monkeypatch.setattr(engine, "get_plan", plan)
    monkeypatch.setattr(engine, "tokens_month", lambda _uid: 0)
    monkeypatch.setattr(engine, "active_runs", lambda _uid: 0)
    monkeypatch.setattr(engine, "chat_turn", chat_turn)
    monkeypatch.setattr(engine, "run_view", lambda r: r)
    monkeypatch.setattr(costs, "month", month)
    monkeypatch.setattr(hermes, "call", no_sessions)

    async with client() as c:
        chat = await c.post("/api/bots/rian/runs", json={"input": "Buat caption", "session_id": "web-a"},
                            headers=hdr(EMP_A))
        assert chat.status_code == 202, chat.text

        runs = await c.get("/api/runs", headers=hdr(EMP_A))
        assert runs.status_code == 200

        usage = await c.get("/api/usage", headers=hdr(EMP_A))
        assert usage.status_code == 200 and usage.json()["state"] == "ok"

        history = await c.get("/api/bots/rian/sessions", headers=hdr(EMP_A))
        assert history.status_code == 200

        # Pelanggan: reachable (the conversation does not exist, so 404 — never a 403)
        takeover = await c.post("/api/conversations/tidak-ada/takeover", headers=hdr(EMP_A))
        assert takeover.status_code == 404 and "Percakapan" in takeover.json()["error"]


# ---------- chat privacy ----------

@pytest.mark.anyio
async def test_chat_privacy_employee_own_only_and_admin_reads_all(store, monkeypatch):
    async def messages(_bot, _method, path, **_k):
        return httpx.Response(200, json={"data": [{"role": "user", "content": path}]})

    monkeypatch.setattr(hermes, "call", messages)
    async with client() as c:
        own = await c.get("/api/bots/rian/sessions/web-a/messages", headers=hdr(EMP_A))
        assert own.status_code == 200, own.text

        other = await c.get("/api/bots/rian/sessions/web-b/messages", headers=hdr(EMP_A))
        assert other.status_code == 404, other.text

        owner_legacy = await c.get("/api/bots/rian/sessions/web-o/messages", headers=hdr(EMP_A))
        assert owner_legacy.status_code == 404  # a conversation started before members existed is the owner's

        admin = await c.get("/api/bots/rian/sessions/web-b/messages", headers=hdr(OWNER))
        assert admin.status_code == 200

        listing = await c.get("/api/bots/rian/sessions", headers=hdr(EMP_A))
        assert listing.status_code == 200


@pytest.mark.anyio
async def test_history_pages_hide_other_peoples_chats_and_top_up_thin_pages(store, monkeypatch):
    """Hermes pages before the privacy filter, so a page full of the owner's chats must not look like the end to staff."""
    listed = [{"id": f"web-x{i}", "source": "api_server", "last_active": 100 - i} for i in range(6)]
    listed[4]["id"] = "web-a"
    tenant = store.sessions["web-a"]["user_id"]
    for s in listed:
        store.sessions.setdefault(s["id"], {"session_id": s["id"], "user_id": tenant, "bot_id": "rian", "created_by": OWNER})
    paths: list[str] = []

    async def hermes_api(_bot, _method, path, **_k):
        paths.append(path)
        url = httpx.URL(path)
        if url.path != "/api/sessions":
            sid = url.path.rsplit("/", 1)[1]
            return httpx.Response(200, json={"session": next(s for s in listed if s["id"] == sid)})
        at, n = int(url.params["offset"]), int(url.params["limit"])
        return httpx.Response(200, json={"data": listed[at:at + n], "has_more": at + n < len(listed)})

    monkeypatch.setattr(hermes, "call", hermes_api)
    async with client() as c:
        staff = (await c.get("/api/bots/rian/sessions?limit=2", headers=hdr(EMP_A))).json()
        assert [s["id"] for s in staff["data"]] == ["web-a"] and staff["next"] is None
        assert len(paths) == 3  # two pages of other people's chats, then the one with their own

        first = (await c.get("/api/bots/rian/sessions?limit=2", headers=hdr(OWNER))).json()
        assert [s["id"] for s in first["data"]] == ["web-x0", "web-x1"] and first["next"] == 2
        second = (await c.get("/api/bots/rian/sessions?limit=2&offset=2", headers=hdr(OWNER))).json()
        assert [s["id"] for s in second["data"]] == ["web-x2", "web-x3"] and second["next"] == 4

        opened = (await c.get("/api/bots/rian/sessions?limit=2&sid=web-x5", headers=hdr(OWNER))).json()
        assert [s["id"] for s in opened["data"]] == ["web-x0", "web-x1", "web-x5"] and opened["next"] == 2


# ---------- members, forced change ----------

@pytest.mark.anyio
async def test_member_with_a_temporary_password_may_only_change_it(store):
    store.users[EMP_A]["must_change_password"] = True
    store.users[EMP_A]["password_hash"], store.users[EMP_A]["salt"] = auth.hash_password("Sementara1")
    async with client() as c:
        blocked = await c.get("/api/bots", headers=hdr(EMP_A))
        assert blocked.status_code == 403
        assert blocked.json()["password_change_required"] is True
        assert "kata sandi" in blocked.json()["error"].lower()

        profile = await c.get("/api/auth/me", headers=hdr(EMP_A))
        assert profile.status_code == 200

        wrong = await c.post("/api/auth/password",
                             json={"current_password": "salah", "new_password": "Rahasia123"},
                             headers=hdr(EMP_A))
        assert wrong.status_code == 403 and "tidak cocok" in wrong.json()["error"]

        ok = await c.post("/api/auth/password",
                          json={"current_password": "Sementara1", "new_password": "Rahasia123"},
                          headers=hdr(EMP_A))
    assert ok.status_code == 200 and ok.json()["ok"] is True
    assert store.users[EMP_A]["must_change_password"] is False
    assert any("update users set salt" in s for s, _ in store.inserts)


@pytest.mark.anyio
async def test_owner_is_never_deactivated_and_a_member_can_be(store):
    async with client() as c:
        owner = await c.patch(f"/api/workspace/members/{OWNER}", json={"is_active": False}, headers=hdr(OWNER))
        assert owner.status_code == 403 and "Pemilik usaha" in owner.json()["error"]

        gone = await c.patch(f"/api/workspace/members/{EMP_B}", json={"is_active": False}, headers=hdr(OWNER))
        assert gone.status_code == 200, gone.text
        assert gone.json()["member"]["is_active"] is False
    assert store.users[EMP_B]["is_active"] is False and store.users[EMP_B]["token_version"] == 1

    async with client() as c:
        back = await c.patch(f"/api/workspace/members/{EMP_B}", json={"is_active": True}, headers=hdr(OWNER))
        assert back.status_code == 200 and back.json()["member"]["is_active"] is True


@pytest.mark.anyio
async def test_members_section_is_admin_only_and_shows_the_seats(store):
    async with client() as c:
        r = await c.get("/api/workspace", headers=hdr(OWNER))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["workspace"] == {"id": WS, "name": "Colorbox"}
    assert body["seats"]["used"] == 3 and body["seats"]["max"] == 3
    assert [m["role_label"] for m in body["members"]] == ["Pemilik", "Karyawan", "Karyawan"]


# ---------- groups ----------

@pytest.fixture
def group_env(store, monkeypatch):
    started = []

    async def fake_members(_gid):
        return [{"bot_id": "rian", "name": "Rian", "role": "Copywriter", "team": "marketing", "color": "amber"},
                {"bot_id": "diana", "name": "Diana", "role": "Director", "team": "marketing", "color": "teal"}]

    async def fake_humans(_gid):
        return [{"id": OWNER, "name": "Hendrawan", "role": "owner"}, {"id": EMP_A, "name": "Siti", "role": "cs"}]

    async def plan(_uid):
        return PLANS["starter"]

    async def check_quota(_uid):
        return None

    monkeypatch.setattr(groups, "members", fake_members)
    monkeypatch.setattr(groups, "human_members", fake_humans)
    monkeypatch.setattr(groups, "engine", _Engine(plan, check_quota))
    monkeypatch.setattr(groups, "kb", _Kb())

    def start(_uid, _gid, msgs):
        started.append(msgs)

    monkeypatch.setattr(groups, "_start_loop", start)
    return started


class _Engine:
    def __init__(self, plan, check_quota):
        self.get_plan, self.check_quota = plan, check_quota


class _Kb:
    async def owned_ids(self, _uid, items):
        return []

    async def save_links(self, _uid, _text):
        return []


@pytest.mark.anyio
async def test_group_with_colleagues_answers_only_when_mentioned(store, group_env):
    """Owner + AI employees: unchanged. Two people: a bot answers only when the message names it."""
    gid = str(uuid.UUID(int=1))
    with_name = await groups.send(OWNER, gid, "@Rian tolong buat caption", "queue", sender={"id": OWNER, "name": "Hendrawan"})
    assert with_name.get("waiting_for_mention") is None
    assert len(group_env) == 1  # the bot was asked

    plain = await groups.send(OWNER, gid, "Rapat besok jam 9 ya", "queue", sender={"id": OWNER, "name": "Hendrawan"})
    assert plain["waiting_for_mention"] is True
    assert len(group_env) == 1  # nothing new was started for the AI employees

    row = store.messages[max(store.messages)]
    assert row["sender_name"] == "Hendrawan"  # the room shows who wrote it


def test_mention_matches_name_or_slug_case_insensitively():
    mems = [{"bot_id": "rian", "name": "Rian"}, {"bot_id": "budi", "name": "Budi Santoso"}]
    assert groups._mentioned("@rian halo", mems) == {"rian"}
    assert groups._mentioned("@RIAN halo", mems) == {"rian"}
    assert groups._mentioned("@Budi Santoso tolong", mems) == {"budi"}
    assert groups._mentioned("halo semua", mems) == set()


@pytest.mark.anyio
async def test_group_loop_asks_only_the_mentioned_bot_when_colleagues_are_present(store, monkeypatch):
    asked = []

    async def turn(_gid, _st, bot, _g, _mems, mention_only=False):
        asked.append((bot["bot_id"], mention_only))
        return None

    async def q1(sql, *params):
        if "select * from groups where id = %s" in sql.lower():
            return store.groups["g1"]
        raise AssertionError(sql)

    async def plan(_uid):
        return PLANS["starter"]

    monkeypatch.setattr(groups, "members", lambda _g: _bots())
    monkeypatch.setattr(groups, "human_members", lambda _g: _humans())
    monkeypatch.setattr(groups, "_turn", turn)
    monkeypatch.setattr(engine, "get_plan", plan)
    monkeypatch.setattr(db, "q1", q1)

    st = groups.SendState("send", OWNER)
    await groups._loop_body(str(store.groups["g1"]["id"]), st, [(1, "@Diana bantu ya")])
    assert asked == [("diana", True)]


@pytest.mark.anyio
async def test_group_loop_stays_unchanged_for_the_owner_alone_and_ai(store, monkeypatch):
    asked = []

    async def turn(_gid, _st, bot, _g, _mems, mention_only=False):
        asked.append((bot["bot_id"], mention_only))
        return None

    async def q1(sql, *params):
        if "select * from groups where id = %s" in sql.lower():
            return store.groups["g1"]
        raise AssertionError(sql)

    async def no_colleagues(_g):
        return []  # the owner sees every group without being stored as a member

    async def plan(_uid):
        return PLANS["starter"]

    monkeypatch.setattr(groups, "members", lambda _g: _bots())
    monkeypatch.setattr(groups, "human_members", no_colleagues)
    monkeypatch.setattr(groups, "_turn", turn)
    monkeypatch.setattr(engine, "get_plan", plan)
    monkeypatch.setattr(db, "q1", q1)

    st = groups.SendState("send", OWNER)
    await groups._loop_body(str(store.groups["g1"]["id"]), st, [(1, "Rapat besok")])
    assert [b for b, _ in asked] == ["rian", "diana"]  # exactly the old behaviour
    assert all(mention is False for _, mention in asked)


async def _bots():
    return [{"bot_id": "rian", "name": "Rian", "role": "Copywriter", "team": "marketing", "color": "amber"},
            {"bot_id": "diana", "name": "Diana", "role": "Director", "team": "marketing", "color": "teal"}]


async def _humans():
    return [{"id": OWNER, "name": "Hendrawan", "role": "owner"}, {"id": EMP_A, "name": "Siti", "role": "cs"}]


@pytest.mark.anyio
async def test_group_messages_never_reach_another_workspace(store):
    """Live frames are keyed by the workspace tenant: a browser of another business receives nothing."""
    mine, theirs = hub.subscribe(f"user:{OWNER}"), hub.subscribe(f"user:{OUTSIDER}")
    try:
        await groups.post(str(store.groups["g1"]["id"]), "user", "Halo tim", sender={"id": EMP_A, "name": "Siti"})
        assert theirs.empty(), "grup workspace lain tidak boleh menerima pesan"
        assert not mine.empty()
        type_, data = mine.get_nowait()
        assert type_ == "group_message"
        assert data["message"]["sender_name"] == "Siti"
    finally:
        hub.unsubscribe(f"user:{OWNER}", mine)
        hub.unsubscribe(f"user:{OUTSIDER}", theirs)


@pytest.mark.anyio
async def test_employee_sees_only_the_groups_they_belong_to(store):
    async with client() as c:
        emp = await c.get("/api/groups", headers=hdr(EMP_A))
        admin = await c.get("/api/groups", headers=hdr(OWNER))
    assert [g["name"] for g in emp.json()] == ["Promo"]  # g1 has Siti, g2 does not
    assert [g["name"] for g in admin.json()] == ["Promo", "Internal"]


@pytest.mark.anyio
async def test_group_of_another_workspace_is_404_for_a_member(store):
    async with client() as c:
        r = await c.get(f"/api/groups/{uuid.UUID(int=2)}/messages", headers=hdr(EMP_A))
    assert r.status_code == 404 and r.json() == {"error": "Grup tidak ditemukan"}


# ---------- seats: one place ----------

def test_seat_allowance_comes_from_the_plan_max_seats_and_names_one_contact():
    # Seats are the package's own number, never the AI-employee allowance.
    assert workspace.seat_limit({"id": "starter", "max_bots": 3, "max_seats": 2}) == 2
    assert workspace.seat_limit({"id": "pro", "max_bots": 10, "max_seats": 10}) == 10
    assert workspace.seat_limit({"id": "bisnis", "max_bots": 30, "max_seats": 50}) == 50
    assert workspace.seat_message("Pro", 10, 10) == (
        "Kursi paket Pro sudah penuh (10 dari 10). Butuh lebih? Hubungi tim Pegawai AI di admin@pegawai.ai.")
