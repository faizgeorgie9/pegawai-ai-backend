"""Self-registration: a business workspace from the signup screen (name, email, password, business, plan).

The store is a small in-memory stand-in for the two inserts this route makes, so the test states exactly
what a new owner gets and what a refused signup never creates.
"""
import pytest
from httpx import ASGITransport, AsyncClient

from bff import auth, config, db
from bff.main import app

PLANS = {
    "starter": {"id": "starter", "name": "Starter", "max_bots": 3, "max_groups": 1,
                "max_concurrent_runs": 1, "sort": 1, "monthly_usd": None},
    "pro": {"id": "pro", "name": "Pro", "max_bots": 10, "max_groups": 5,
            "max_concurrent_runs": 3, "sort": 2, "monthly_usd": None},
    "bisnis": {"id": "bisnis", "name": "Bisnis", "max_bots": 30, "max_groups": 20,
               "max_concurrent_runs": 8, "sort": 3, "monthly_usd": None},
}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def fresh_rate_limit():
    auth._auth_hits.clear()
    yield
    auth._auth_hits.clear()


class Store:
    def __init__(self):
        self.plans = {k: dict(v) for k, v in PLANS.items()}
        self.users = {}
        self.workspaces = []
        self.commands = []

    async def q(self, sql, *params):
        raise AssertionError(f"query tidak tertangani: {sql}")

    async def q1(self, sql, *params):
        s = " ".join(sql.lower().split())
        if s.startswith("select * from plans where id = %s"):
            return self.plans.get(params[0])
        if s.startswith("select id from users where lower(email) = %s"):
            row = next((u for u in self.users.values() if (u["email"] or "").lower() == params[0]), None)
            return {"id": row["id"]} if row else None
        raise AssertionError(f"query tidak tertangani: {sql}")

    async def ex(self, sql, *params):
        s = " ".join(sql.lower().split())
        self.commands.append((s, params))
        if s.startswith("insert into workspaces"):
            ws_id, name, owner, tenant, plan_id = params
            self.workspaces.append({"id": ws_id, "name": name, "owner_user_id": owner,
                                    "tenant_user_id": tenant, "plan_id": plan_id})
            return
        if s.startswith("insert into users"):
            uid, name, email, salt, pw_hash, company, plan_id = params
            self.users[uid] = {"id": uid, "name": name, "email": email, "salt": salt,
                               "password_hash": pw_hash, "role": "owner", "company": company,
                               "plan_id": plan_id, "workspace_id": None}
            return
        if s.startswith("update users set workspace_id"):
            self.users[params[1]]["workspace_id"] = params[0]
            return
        raise AssertionError(f"perintah tidak tertangani: {sql}")


@pytest.fixture
def store(monkeypatch):
    st = Store()
    monkeypatch.setattr(config, "ALLOW_REGISTER", True)
    monkeypatch.setattr(db, "q", st.q)
    monkeypatch.setattr(db, "q1", st.q1)
    monkeypatch.setattr(db, "ex", st.ex)
    return st


def client():
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


BODY = {"name": "Rina Wijaya", "email": "Rina@Contoh.id", "password": "Rahasia123",
        "company": "Toko Rina", "plan_id": "pro"}


@pytest.mark.anyio
async def test_registration_is_closed_unless_the_operator_opens_it(store, monkeypatch):
    monkeypatch.setattr(config, "ALLOW_REGISTER", False)
    async with client() as c:
        r = await c.post("/api/auth/register", json=BODY)
    assert r.status_code == 403 and "belum dibuka" in r.json()["error"]
    assert store.users == {} and store.workspaces == []


@pytest.mark.anyio
async def test_a_new_business_is_created_owned_by_the_signer_up_on_the_chosen_plan(store):
    async with client() as c:
        r = await c.post("/api/auth/register", json=BODY)
    assert r.status_code == 200, r.text
    body = r.json()
    user = body["user"]
    assert user["role"] == "owner" and user["company"] == "Toko Rina"
    assert user["email"] == "rina@contoh.id" and user["plan_id"] == "pro"
    assert user["workspace_id"] and user["workspace_name"] == "Toko Rina"
    assert user["must_change_password"] is False
    assert auth.decode_token(body["token"])["sub"] == user["id"]

    assert len(store.workspaces) == 1
    ws = store.workspaces[0]
    assert ws == {"id": user["workspace_id"], "name": "Toko Rina", "owner_user_id": user["id"],
                  "tenant_user_id": user["id"], "plan_id": "pro"}
    assert store.users[user["id"]]["plan_id"] == "pro"


@pytest.mark.anyio
@pytest.mark.parametrize("field,value,message", [
    ("plan_id", "", "Pilih paket"),
    ("plan_id", "enterprise", "Pilih paket"),
    ("password", "pendek7", "minimal 8 karakter"),
    ("company", "", "Nama usaha wajib diisi"),
    ("name", "", "Nama Anda wajib diisi"),
    ("email", "bukan-email", "Email belum benar"),
])
async def test_bad_signup_fields_are_refused_before_anything_is_created(store, field, value, message):
    async with client() as c:
        r = await c.post("/api/auth/register", json={**BODY, field: value})
    assert r.status_code == 400, r.text
    assert message in r.json()["error"]
    assert store.users == {} and store.workspaces == []


@pytest.mark.anyio
async def test_an_email_that_already_has_an_account_is_refused_plainly(store):
    store.users["user_lama"] = {"id": "user_lama", "name": "Lama", "email": "rina@contoh.id"}
    async with client() as c:
        r = await c.post("/api/auth/register", json=BODY)
    assert r.status_code == 400
    assert r.json()["error"] == "Email ini sudah punya akun. Silakan masuk, atau pakai email lain."
    assert store.workspaces == []


@pytest.mark.anyio
async def test_signup_shares_the_login_abuse_guard(store, monkeypatch):
    monkeypatch.setattr(auth, "AUTH_RATE_MAX", 2)
    async with client() as c:
        first = await c.post("/api/auth/register", json=BODY)
        second = await c.post("/api/auth/register", json={**BODY, "email": "lain@contoh.id"})
        third = await c.post("/api/auth/register", json={**BODY, "email": "ketiga@contoh.id"})
    assert first.status_code == 200 and second.status_code == 200
    assert third.status_code == 429 and "Terlalu banyak" in third.json()["error"]
