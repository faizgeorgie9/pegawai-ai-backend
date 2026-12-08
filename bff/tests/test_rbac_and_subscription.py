"""Tests for Sprint 7 RBAC (Least Privilege) and Subscription Package Framework."""
import pytest
from httpx import ASGITransport, AsyncClient

from bff import auth, bots, db, engine, subscription
from bff.errors import ApiError
from bff.main import app


def _mock_user(monkeypatch, uid: str, role: str):
    async def _fake_load(_payload):
        return {"id": uid, "email": f"{uid}@pegawai.ai", "role": role, "name": uid, "is_active": True, "token_version": 0}
    monkeypatch.setattr(auth, "load_user_for_token", _fake_load)
    token = auth.create_token(uid, f"{uid}@pegawai.ai", role=role, name=uid)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.anyio
async def test_rbac_blocks_non_admin_bot_crud_and_allows_read(monkeypatch):
    hdr_emp = _mock_user(monkeypatch, "emp_1", "member")

    async def _fake_list_bots(uid):
        return [{"id": "siti", "name": "Siti"}]
    monkeypatch.setattr(bots, "list_bots", _fake_list_bots)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Read-only GET /api/bots is allowed for non-admin
        r_get = await client.get("/api/bots", headers=hdr_emp)
        assert r_get.status_code == 200

        # Mutating bot/skill/plan routes are strictly blocked with 403 for non-admin
        assert (await client.post("/api/bots", headers=hdr_emp, json={"name": "Baru"})).status_code == 403
        assert (await client.patch("/api/bots/siti", headers=hdr_emp, json={"name": "Ubah"})).status_code == 403
        assert (await client.delete("/api/bots/siti", headers=hdr_emp)).status_code == 403
        assert (await client.put("/api/agents/siti/skills", headers=hdr_emp, json={"name": "tts", "enabled": True})).status_code == 403
        assert (await client.put("/api/me/plan", headers=hdr_emp, json={"plan_id": "bisnis"})).status_code == 403


def test_subscription_model_tier_and_seat_and_credit_limits():
    gratis = {"id": "gratis", "name": "Gratis", "max_bots": 3, "max_groups": 1, "monthly_tokens": 200000}
    bisnis = {"id": "bisnis", "name": "Bisnis", "max_bots": 30, "max_groups": 20, "monthly_tokens": 20000000}

    assert subscription.classify_model_tier("deepseek-v4.1-flash") == "fast"
    assert subscription.classify_model_tier("claude-sonnet-4") == "balanced"
    assert subscription.classify_model_tier("claude-opus-4") == "advanced"

    # Fast model allowed on gratis; advanced model blocked with 402
    subscription.check_model_tier(gratis, "deepseek-v4.1-flash")
    with pytest.raises(ApiError) as exc:
        subscription.check_model_tier(gratis, "claude-opus-4")
    assert exc.value.status == 402

    # Advanced model allowed on bisnis
    subscription.check_model_tier(bisnis, "claude-opus-4")

    # Seat quota enforced
    subscription.check_seat_quota(gratis, 1)
    with pytest.raises(ApiError) as exc_seat:
        subscription.check_seat_quota(gratis, 2)
    assert exc_seat.value.status == 402

    # Credit percent clamped 0.0 - 100.0
    assert subscription.compute_credit_percent(100000, 200000) == 50.0
    assert subscription.compute_credit_percent(500000, 200000) == 100.0
    assert subscription.compute_credit_percent(0, 200000) == 0.0


@pytest.mark.anyio
async def test_subscription_status_endpoint(monkeypatch):
    hdr_admin = _mock_user(monkeypatch, "adm_1", "admin")

    async def _fake_plan(_uid):
        return {
            "id": "pro", "name": "Pro", "max_bots": 10, "max_groups": 5, "max_seats": 10,
            "monthly_tokens": 3000000, "monthly_usd": None,
            "allowed_model_tiers": ["fast", "balanced"], "storage_quota_bytes": 5 * 1024**3,
        }

    async def _fake_q1(sql, *params):
        if "FROM bots" in sql:
            return {"n": 4}
        if "FROM groups" in sql:
            return {"n": 2}
        if "FROM users" in sql:
            return {"n": 3}
        if "FROM artifacts" in sql:
            return {"n": 1024 * 1024}
        if "FROM kb_items" in sql:
            return {"n": 512 * 1024}
        return {"n": 0}

    async def _fake_tokens(_uid):
        return 750000

    async def _fake_month(_uid, _limit):
        return {"cost": "0.00", "limit": None, "remaining": None, "percent": None, "state": "ok", "basis": "tokens"}

    monkeypatch.setattr(engine, "get_plan", _fake_plan)
    monkeypatch.setattr(engine, "tokens_month", _fake_tokens)
    monkeypatch.setattr(db, "q1", _fake_q1)
    monkeypatch.setattr(subscription.costs, "month", _fake_month)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/api/subscription/status", headers=hdr_admin)
    assert r.status_code == 200
    body = r.json()
    assert body["plan"]["id"] == "pro"
    assert body["bots"] == {"used": 4, "limit": 10}
    assert body["seats"] == {"used": 3, "limit": 10}
    assert body["credit"]["percent"] == 25.0
    assert body["models"]["allowed_tiers"] == ["fast", "balanced"]
    assert body["storage"]["used_bytes"] == 1536 * 1024
    assert body["storage"]["vps_total_bytes"] > 0
