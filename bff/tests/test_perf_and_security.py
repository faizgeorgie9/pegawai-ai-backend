from datetime import datetime, timezone
from types import SimpleNamespace

import psycopg
import pytest

from bff import auth, costs, db, groups, main, scheduler, settings, tasks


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
async def test_scheduler_tick_returns_idle_when_nothing_pending(monkeypatch):
    async def mock_materialize():
        return False

    async def mock_release():
        return None

    async def mock_claim():
        return None

    async def mock_q1(sql, *params):
        return {"busy": False}

    monkeypatch.setattr(scheduler, "materialize", mock_materialize)
    monkeypatch.setattr(tasks, "release_due", mock_release)
    monkeypatch.setattr(tasks, "claim", mock_claim)
    monkeypatch.setattr(db, "q1", mock_q1)

    assert await scheduler.tick() is False

    async def mock_q1_busy(sql, *params):
        return {"busy": True}

    monkeypatch.setattr(db, "q1", mock_q1_busy)
    assert await scheduler.tick() is True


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
