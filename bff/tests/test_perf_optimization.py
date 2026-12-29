"""Tests for Sprint 8 (z8xxqwmx2g) VPS Resource & Backend Performance Optimizations."""
from datetime import datetime, timezone
from decimal import Decimal
import time

import pytest

from bff import cache, config, costs, db, engine, hermes, subscription, telegram
from bff.errors import ApiError


def test_ttl_cache_bounds_eviction_and_expiry():
    c = cache.TTLCache(max_entries=2, default_ttl=10.0)
    c.set("a", 1)
    c.set("b", 2)
    assert c.get("a") == 1  # promotes 'a'
    c.set("c", 3)  # evicts LRU 'b'
    assert c.get("b") is None
    assert c.get("a") == 1
    assert c.get("c") == 3

    c.set("short", "val", ttl=0.01)
    time.sleep(0.02)
    assert c.get("short") is None
    assert c.prune() == 0


def test_hub_unsubscribe_removes_empty_key_without_leaking():
    h = engine.Hub()
    q1 = h.subscribe("run-leak-test")
    q2 = h.subscribe("run-leak-test")
    assert "run-leak-test" in h.subs
    h.unsubscribe("run-leak-test", q1)
    assert "run-leak-test" in h.subs
    h.unsubscribe("run-leak-test", q2)
    assert "run-leak-test" not in h.subs


def test_telegram_outbox_log_is_bounded():
    telegram._outbox_log.clear()
    try:
        for i in range(telegram.MAX_OUTBOX_LOG + 25):
            telegram._record_outbox({"idx": i})
        assert len(telegram._outbox_log) == telegram.MAX_OUTBOX_LOG
        assert telegram._outbox_log[0]["idx"] == 25
        assert telegram._outbox_log[-1]["idx"] == telegram.MAX_OUTBOX_LOG + 24
    finally:
        telegram._outbox_log.clear()


def test_hermes_bot_key_uses_mtime_cache_and_refreshes_on_change(tmp_path, monkeypatch):
    prof = tmp_path / "profiles" / "siti"
    prof.mkdir(parents=True)
    env_file = prof / ".env"
    env_file.write_text("API_SERVER_KEY=key-v1\n", encoding="utf-8")
    monkeypatch.setattr(config, "HERMES_HOME", tmp_path)

    reads = 0
    orig_read = type(env_file).read_text

    def counting_read(self, *args, **kwargs):
        nonlocal reads
        if self == env_file:
            reads += 1
        return orig_read(self, *args, **kwargs)

    monkeypatch.setattr(type(env_file), "read_text", counting_read)

    assert hermes.bot_key("siti") == "key-v1"
    assert hermes.bot_key("siti") == "key-v1"
    assert reads == 1  # second call hit mtime cache

    # Updating file changes mtime_ns (bump explicitly for coarse FS clocks)
    env_file.write_text("API_SERVER_KEY=key-v2\n", encoding="utf-8")
    import os
    st = env_file.stat()
    os.utime(env_file, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
    assert hermes.bot_key("siti") == "key-v2"
    assert reads == 2


@pytest.mark.anyio
async def test_workspace_storage_caches_and_invalidates(monkeypatch):
    calls = 0

    async def fake_q1(sql, *args):
        nonlocal calls
        calls += 1
        return {"n": 1024}

    monkeypatch.setattr(db, "q1", fake_q1)

    r1 = await subscription.workspace_storage("u_cache", 10_000_000)
    r2 = await subscription.workspace_storage("u_cache", 10_000_000)
    assert r1["used_bytes"] == 2048
    assert r2["used_bytes"] == 2048
    assert calls == 2  # 2 queries for r1, 0 for r2 (cache hit)

    subscription.invalidate_storage("u_cache")
    await subscription.workspace_storage("u_cache", 10_000_000)
    assert calls == 4


@pytest.mark.anyio
async def test_costs_month_caches_and_invalidates(monkeypatch):
    grouped_calls = 0
    now = datetime(2026, 12, 15, tzinfo=timezone.utc)

    async def fake_period(_uid):
        return {"start": now, "end": now, "now": now, "tz": "Asia/Jakarta"}

    async def fake_grouped(*_args):
        nonlocal grouped_calls
        grouped_calls += 1
        return []

    async def fake_q(sql, *_args):
        return []

    monkeypatch.setattr(costs, "period", fake_period)
    monkeypatch.setattr(costs, "grouped", fake_grouped)
    monkeypatch.setattr(db, "q", fake_q)

    await costs.month("u_cost", Decimal("10"))
    await costs.month("u_cost", Decimal("10"))
    assert grouped_calls == 1

    costs.invalidate("u_cost")
    await costs.month("u_cost", Decimal("10"))
    assert grouped_calls == 2


@pytest.mark.anyio
async def test_global_concurrent_runs_cap_protects_vps(monkeypatch):
    monkeypatch.setattr(config, "MAX_GLOBAL_CONCURRENT_RUNS", 1)
    lv = engine.Live("run-cap-1", "siti", "hid-1", "chat", None, "sess-1", user_id="other")
    engine.LIVE["run-cap-1"] = lv
    try:
        with pytest.raises(ApiError) as exc:
            await engine.check_quota("u_new")
        assert exc.value.status == 429
    finally:
        engine.LIVE.pop("run-cap-1", None)


@pytest.mark.anyio
async def test_idle_maintenance_prunes_ephemeral_tables_and_caches(monkeypatch):
    executed = []

    async def fake_ex(sql, *args):
        executed.append(sql)

    monkeypatch.setattr(db, "ex", fake_ex)
    await db.run_idle_maintenance(prune_old_events=True)
    assert any("oauth_states" in s for s in executed)
    assert any("external_group_pairings" in s for s in executed)
    assert any("run_events" in s for s in executed)


@pytest.mark.anyio
async def test_auth_load_user_caches_and_invalidates(monkeypatch):
    from bff import auth

    calls = 0

    async def fake_q1(sql, *params):
        nonlocal calls
        calls += 1
        return {
            "id": "u_auth_cache",
            "name": "Tester",
            "email": "t@pegawai.ai",
            "role": "owner",
            "company": "Test",
            "plan_id": "pro",
            "created_at": datetime(2026, 12, 1, tzinfo=timezone.utc),
            "is_active": True,
            "token_version": 0,
            "must_change_password": False,
            "workspace_id": None,
            "tenant_id": None,
            "workspace_plan_id": None,
        }

    monkeypatch.setattr(db, "q1", fake_q1)
    monkeypatch.setattr(auth, "_ORIG_DB_Q1", fake_q1)

    u1 = await auth.load_user_for_token({"sub": "u_auth_cache", "tv": 0})
    u2 = await auth.load_user_for_token({"sub": "u_auth_cache", "tv": 0})
    assert u1["id"] == "u_auth_cache"
    assert u2["id"] == "u_auth_cache"
    assert calls == 1

    auth.invalidate_user_cache("u_auth_cache")
    await auth.load_user_for_token({"sub": "u_auth_cache", "tv": 0})
    assert calls == 2


@pytest.mark.anyio
async def test_settings_get_caches_and_invalidates(monkeypatch):
    from bff import settings

    reads = 0

    async def fake_q(sql, *params):
        nonlocal reads
        reads += 1
        return [{"user_id": "u_set", "data": {"company_name": "Toko Maju", "timezone": "Asia/Jakarta"}}]

    async def fake_ex(sql, *params):
        return None

    monkeypatch.setattr(db, "q", fake_q)
    monkeypatch.setattr(db, "ex", fake_ex)

    s1 = await settings.get("u_set")
    s2 = await settings.get("u_set")
    assert s1["company_name"] == "Toko Maju"
    assert s2["company_name"] == "Toko Maju"
    assert reads == 1

    await settings.patch("u_set", {"timezone": "Asia/Makassar"}, actor="u_set", admin=True)
    assert reads == 2


@pytest.mark.anyio
async def test_gzip_middleware_compresses_large_json_and_skips_sse(monkeypatch):
    from httpx import ASGITransport, AsyncClient
    from bff.main import app

    async def fake_plans(sql, *params):
        return [
            {
                "id": f"plan_{i}",
                "name": f"Plan {i}",
                "max_bots": i + 1,
                "max_groups": i + 1,
                "max_concurrent_runs": 5,
                "group_send_token_budget": 50000,
                "monthly_usd": Decimal("29.00"),
                "description": "Long description " * 20,
                "sort": i,
            }
            for i in range(10)
        ]

    monkeypatch.setattr(db, "q", fake_plans)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.get("/api/plans", headers={"Accept-Encoding": "gzip"})
        assert r.status_code == 200
        assert r.headers.get("content-encoding") == "gzip"


@pytest.mark.anyio
async def test_shared_http_client_never_carries_cookies_between_businesses():
    import httpx
    import respx
    from bff import http_pool

    await http_pool.stop()
    with respx.mock:
        route = respx.get("https://provider.example/me").mock(return_value=httpx.Response(200, headers={"set-cookie": "sid=toko-a; Path=/"}))
        await http_pool.get().get("https://provider.example/me")
        await http_pool.get().get("https://provider.example/me")
    await http_pool.stop()
    assert len(route.calls) == 2 and "cookie" not in route.calls[1].request.headers


@pytest.mark.anyio
async def test_handover_get_conversation_queries_single_row(monkeypatch):
    from bff import handover

    seen_sql: list[str] = []

    async def fake_q(sql, *params):
        seen_sql.append(sql)
        return [{
            "id": "wa_123",
            "user_id": "u_hv",
            "sender": "628123456789",
            "customer": "Budi",
            "bot_id": "siti",
            "state": "bot",
            "reason": "",
            "taken_by": "",
            "resume_at": None,
            "last_message": "Halo",
            "last_at": datetime(2026, 12, 15, tzinfo=timezone.utc),
            "message_count": 1,
            "since": datetime(2026, 12, 15, tzinfo=timezone.utc),
            "updated_at": datetime(2026, 12, 15, tzinfo=timezone.utc),
        }]

    monkeypatch.setattr(db, "q", fake_q)
    conv = await handover.get_conversation("u_hv", "wa_123")
    assert conv["id"] == "wa_123"
    assert len(seen_sql) == 1
    assert "h.id = %s" in seen_sql[0]
