from datetime import datetime, timezone
from types import SimpleNamespace

from httpx import ASGITransport, AsyncClient
import psycopg
import pytest

from bff import actions, auth, bots, costs, db, groups, handover, main, scheduler, settings, tasks
from bff.errors import ApiError


@pytest.fixture
def anyio_backend():
    return "asyncio"


def _fake_request(peer: str | None, headers: dict[str, str] | None = None):
    return SimpleNamespace(
        client=SimpleNamespace(host=peer) if peer is not None else None,
        headers=headers or {},
    )


def test_client_ip_trusts_proxy_headers_only_from_loopback():
    req_loopback = _fake_request("127.0.0.1", {"x-real-ip": "203.0.113.10", "x-forwarded-for": "198.51.100.1"})
    assert main._client_ip(req_loopback) == "203.0.113.10"

    req_v6 = _fake_request("::1", {"x-forwarded-for": "198.51.100.2, 10.0.0.1"})
    assert main._client_ip(req_v6) == "198.51.100.2"

    req_spoofed = _fake_request("192.0.2.50", {"x-real-ip": "1.2.3.4", "x-forwarded-for": "5.6.7.8"})
    assert main._client_ip(req_spoofed) == "192.0.2.50"


@pytest.mark.anyio
async def test_bot_owner_cache_hit_and_invalidation(monkeypatch):
    calls = 0

    async def mock_q1(sql, *params):
        nonlocal calls
        calls += 1
        return {"user_id": f"owner_{calls}"}

    monkeypatch.setattr(db, "q1", mock_q1)
    monkeypatch.setattr(auth, "_ORIG_DB_Q1", mock_q1)
    auth.invalidate_bot_owner()
    try:
        assert await auth.bot_owner("siti") == "owner_1"
        assert await auth.bot_owner("siti") == "owner_1"
        assert calls == 1

        auth.invalidate_bot_owner("siti")
        assert await auth.bot_owner("siti") == "owner_2"
        assert calls == 2
    finally:
        auth.invalidate_bot_owner()


@pytest.mark.anyio
async def test_fallback_owner_is_cached_until_an_account_is_deactivated(monkeypatch):
    """A Hermes profile without a bot pings every 3 minutes; it must not query the database each time."""
    active, calls = "admin_lama", 0

    async def mock_q1(sql, *params):
        nonlocal calls
        calls += 1
        return None if "from bots" in sql else {"id": active}

    monkeypatch.setattr(db, "q1", mock_q1)
    monkeypatch.setattr(auth, "_ORIG_DB_Q1", mock_q1)
    monkeypatch.setattr(auth.config, "SERVICE_USER_ID", "")
    auth.invalidate_bot_owner()
    try:
        assert await auth.service_user("tanpa-pegawai") == "admin_lama"
        before = calls
        assert await auth.service_user("tanpa-pegawai") == "admin_lama"
        assert calls == before
        active = "admin_baru"
        auth.invalidate_bot_owner()
        assert await auth.service_user("tanpa-pegawai") == "admin_baru"
    finally:
        auth.invalidate_bot_owner()


@pytest.mark.anyio
async def test_costs_period_pure_python_timezones_and_december_rollover(monkeypatch):
    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 15, 18, 0, 0, tzinfo=timezone.utc)

    monkeypatch.setattr(costs, "datetime", FixedDateTime)
    for tz_name, expected_start_utc, expected_end_utc in (
        ("Asia/Jakarta", datetime(2026, 11, 30, 17, 0, tzinfo=timezone.utc), datetime(2026, 12, 31, 17, 0, tzinfo=timezone.utc)),
        ("Asia/Makassar", datetime(2026, 11, 30, 16, 0, tzinfo=timezone.utc), datetime(2026, 12, 31, 16, 0, tzinfo=timezone.utc)),
        ("Asia/Jayapura", datetime(2026, 11, 30, 15, 0, tzinfo=timezone.utc), datetime(2026, 12, 31, 15, 0, tzinfo=timezone.utc)),
    ):
        async def mock_get(_uid, tz=tz_name):
            return {"timezone": tz}

        monkeypatch.setattr(settings, "get", mock_get)
        p = await costs.period("u1")
        assert p["tz"] == tz_name
        assert p["start"] == expected_start_utc
        assert p["end"] == expected_end_utc


@pytest.mark.anyio
async def test_groups_list_groups_batches_members_and_humans(monkeypatch):
    calls = []

    async def mock_q(sql, *params):
        calls.append(sql)
        if "from groups where" in sql:
            return [
                {"id": "g1", "name": "Tim A", "created_at": "2026-01-01"},
                {"id": "g2", "name": "Tim B", "created_at": "2026-01-02"},
            ]
        if "from group_members gm" in sql:
            return [
                {"gid": "g1", "bot_id": "siti", "position": 0, "name": "Siti", "role": "CS", "team": "CS", "color": "teal"},
                {"gid": "g2", "bot_id": "rian", "position": 0, "name": "Rian", "role": "Writer", "team": "Mkt", "color": "amber"},
            ]
        if "from group_human_members h" in sql:
            return [{"gid": "g2", "id": "u2", "name": "Budi", "role": "member"}]
        return []

    monkeypatch.setattr(db, "q", mock_q)
    monkeypatch.setattr(groups, "_ORIG_DB_Q", mock_q)
    res = await groups.list_groups("u1")
    assert len(res) == 2
    assert len(calls) == 3  # 1 groups + 1 batched members + 1 batched humans (no N+1)
    assert res[0]["members"][0]["bot_id"] == "siti"
    assert res[0]["mention_only"] is False
    assert res[1]["humans"][0]["name"] == "Budi"
    assert res[1]["mention_only"] is True

    async def mock_empty(sql, *params):
        return []

    monkeypatch.setattr(db, "q", mock_empty)
    assert await groups.list_groups("u1") == []


@pytest.mark.anyio
async def test_scheduler_sleeps_until_the_next_due_task(monkeypatch):
    """Active schedules must not keep the database awake: a 30 s poll used up the Neon plan's monthly compute."""
    from datetime import datetime, timedelta, timezone
    pending = {"ready": False, "at": None}

    async def mock_materialize():
        return None

    async def mock_release():
        return None

    async def mock_claim():
        return None

    async def mock_q1(sql, *params):
        return pending

    monkeypatch.setattr(scheduler, "materialize", mock_materialize)
    monkeypatch.setattr(tasks, "release_due", mock_release)
    monkeypatch.setattr(tasks, "claim", mock_claim)
    monkeypatch.setattr(db, "q1", mock_q1)

    assert await scheduler.tick() == scheduler.IDLE_TICK_SECONDS
    now = datetime.now(timezone.utc)
    pending["at"] = now + timedelta(minutes=10)
    assert 590 < await scheduler.tick() <= 600
    pending["at"] = now + timedelta(days=2)
    assert await scheduler.tick() == scheduler.IDLE_TICK_SECONDS
    pending["at"] = now - timedelta(seconds=5)  # came due between release_due and this read
    assert await scheduler.tick() == 1
    pending["ready"] = True  # waits for its busy employee
    assert await scheduler.tick() == scheduler.TICK_SECONDS


@pytest.mark.anyio
async def test_db_q_retries_once_on_operational_error(monkeypatch):
    attempts = 0
    closed = 0

    class FakeCursor:
        description = [("ok",)]

        async def fetchall(self):
            return [{"ok": 1}]

    class FakeConn:
        async def execute(self, sql, params):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise psycopg.OperationalError("stale connection")
            return FakeCursor()

        async def close(self):
            nonlocal closed
            closed += 1

    class FakeCtx:
        async def __aenter__(self):
            return FakeConn()

        async def __aexit__(self, exc_type, exc, tb):
            return False

    class FakePool:
        def connection(self):
            return FakeCtx()

    monkeypatch.setattr(db, "pool", FakePool())
    rows = await db.q("select 1 as ok")
    assert rows == [{"ok": 1}]
    assert attempts == 2
    assert closed == 1


@pytest.mark.anyio
async def test_db_q_never_replays_a_write(monkeypatch):
    """With autocommit an insert may be committed when the connection error arrives; a replay would duplicate it."""
    attempts = 0

    class FakeConn:
        async def execute(self, sql, params):
            nonlocal attempts
            attempts += 1
            raise psycopg.OperationalError("connection lost after commit")

        async def close(self):
            pass

    class FakeCtx:
        async def __aenter__(self):
            return FakeConn()

        async def __aexit__(self, exc_type, exc, tb):
            return False

    class FakePool:
        def connection(self):
            return FakeCtx()

    monkeypatch.setattr(db, "pool", FakePool())
    with pytest.raises(psycopg.OperationalError):
        await db.q("insert into tasks (title) values (%s) returning id", "x")
    assert attempts == 1


@pytest.mark.anyio
async def test_pool_pings_only_connections_idle_past_the_threshold(monkeypatch):
    pings = []

    async def fake_check(conn):
        pings.append(conn)

    monkeypatch.setattr(db.AsyncConnectionPool, "check_connection", staticmethod(fake_check))

    class Conn:
        pass

    fresh, busy = Conn(), Conn()
    await db._check_if_idle(fresh)  # never used: verified before its first query
    await db._stamp(busy)
    await db._check_if_idle(busy)  # used just now: handed out without a round trip
    assert pings == [fresh]


@pytest.mark.anyio
async def test_bootstrap_returns_consolidated_shell_payload(monkeypatch, signed_in):
    async def mock_get_user_by_id(_uid):
        return {"id": "default", "name": "Pengguna Uji", "email": "uji@pegawai.ai", "role": "admin", "workspace_plan_id": "pro"}

    async def mock_me():
        return {"user": {"id": "default"}, "plan": {"id": "pro", "name": "Pro"}, "limits": {}, "seats": {}, "usage": {}}

    async def mock_settings(_uid, _actor):
        return {"company_name": "Colorbox", "language": "id", "timezone": "Asia/Jakarta", "notify": {"done": True, "failed": True, "input": True}}

    async def mock_bots(_uid):
        return [{"id": "siti", "name": "Siti"}]

    async def mock_groups(_uid, _actor, _admin):
        return [{"id": "g1", "name": "Tim CS"}]

    async def mock_runs(**_kw):
        return []

    async def mock_actions(_uid, _status):
        return [{"id": "a1", "status": "pending"}]

    async def mock_handover(_uid, **_kw):
        return {"items": [], "next": None, "counts": {"needs_human": 2, "human": 0, "bot": 1}}

    monkeypatch.setattr(auth, "get_user_by_id", mock_get_user_by_id)
    monkeypatch.setattr(main, "me", mock_me)
    monkeypatch.setattr(settings, "get", mock_settings)
    monkeypatch.setattr(bots, "list_bots", mock_bots)
    monkeypatch.setattr(groups, "list_groups", mock_groups)
    monkeypatch.setattr(main, "list_runs", mock_runs)
    monkeypatch.setattr(actions, "list_actions", mock_actions)
    monkeypatch.setattr(handover, "list_conversations", mock_handover)

    transport = ASGITransport(app=main.app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/bootstrap", headers=signed_in)
        assert res.status_code == 200
        body = res.json()
        assert body["ok"] is True
        assert body["user"]["plan_id"] == "pro"
        assert body["features"]["output"] is True
        assert body["me"]["plan"]["id"] == "pro"
        assert body["settings"]["company_name"] == "Colorbox"
        assert body["bots"] == [{"id": "siti", "name": "Siti"}]
        assert body["groups"] == [{"id": "g1", "name": "Tim CS"}]
        assert body["runs"] == []
        assert body["actions"] == [{"id": "a1", "status": "pending"}]
        assert body["handover"]["counts"]["needs_human"] == 2


@pytest.mark.anyio
async def test_bootstrap_must_change_password_and_handover_fallback(monkeypatch):
    async def load_temp(_payload):
        return {"id": "u_temp", "name": "Temp", "email": "t@x.id", "role": "member", "is_active": True, "must_change_password": True}

    async def mock_get_user_by_id(_uid):
        return {"id": "u_temp", "name": "Temp", "email": "t@x.id", "role": "member", "must_change_password": True}

    monkeypatch.setattr(auth, "load_user_for_token", load_temp)
    monkeypatch.setattr(auth, "get_user_by_id", mock_get_user_by_id)
    token = auth.create_token("u_temp", "t@x.id", "member", "Temp")

    transport = ASGITransport(app=main.app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/bootstrap", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 200
        body = res.json()
        assert body["must_change_password"] is True
        assert "bots" not in body
        assert "me" not in body

    async def load_ok(_payload):
        return {"id": "u_ok", "name": "Ok", "email": "ok@x.id", "role": "member", "is_active": True}

    async def mock_user_ok(_uid):
        return {"id": "u_ok", "name": "Ok", "email": "ok@x.id", "role": "member"}

    async def mock_me():
        return {}

    async def mock_settings(_uid, _actor):
        return {}

    async def mock_bots(_uid):
        return []

    async def mock_groups(_uid, _actor, _admin):
        return []

    async def mock_runs(**_kw):
        return []

    async def mock_actions(_uid, _status):
        return []

    async def mock_handover_denied(_uid, **_kw):
        raise ApiError(403, "Dilarang")

    monkeypatch.setattr(auth, "load_user_for_token", load_ok)
    monkeypatch.setattr(auth, "get_user_by_id", mock_user_ok)
    monkeypatch.setattr(main, "me", mock_me)
    monkeypatch.setattr(settings, "get", mock_settings)
    monkeypatch.setattr(bots, "list_bots", mock_bots)
    monkeypatch.setattr(groups, "list_groups", mock_groups)
    monkeypatch.setattr(main, "list_runs", mock_runs)
    monkeypatch.setattr(actions, "list_actions", mock_actions)
    monkeypatch.setattr(handover, "list_conversations", mock_handover_denied)

    token_ok = auth.create_token("u_ok", "ok@x.id", "member", "Ok")
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/bootstrap", headers={"Authorization": f"Bearer {token_ok}"})
        assert res.status_code == 200
        assert res.json()["handover"] is None
