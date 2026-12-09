"""The model catalog a business owner reads, and the tools only the Pegawai AI team may open.

The catalog decoration is pure (models_catalog.catalog_view): one provider list, one plan, and the answer every
screen shows. The endpoint tests then prove the route merges that answer and that the platform-only tools refuse
a workspace owner with one plain sentence, while the owner keeps managing their own AI keys.
"""
import pytest
from httpx import ASGITransport, AsyncClient, Response

from bff import ai_accounts, auth, config, db, engine, evaluations, models_catalog, settings
from bff.errors import ApiError
from bff.main import app

PROVIDERS = [
    {
        "slug": "opencode-go",
        "name": "OpenCode Go",
        "own": False,
        "models": ["deepseek-v4.1-flash", "glm-5.3", "claude-opus-5-5", "openai/gpt-6-luna"],
    }
]
PLANS = [
    {"id": "gratis", "name": "Gratis", "allowed_model_tiers": ["fast"]},
    {"id": "pro", "name": "Pro", "allowed_model_tiers": ["fast", "balanced"]},
    {"id": "bisnis", "name": "Bisnis", "allowed_model_tiers": ["fast", "balanced", "advanced"]},
]


def _row(view: dict, model: str) -> dict:
    return next(m for m in view["models"] if m["model"] == model)


def test_catalog_view_carries_labels_tiers_and_the_plan():
    view = models_catalog.catalog_view(PROVIDERS, {"id": "pro", "name": "Pro"}, PLANS)

    flash = _row(view, "deepseek-v4.1-flash")
    assert flash["label"] == "DeepSeek V4.1 Flash"
    assert flash["tier"] == "fast" and flash["plain"] == "Cepat & hemat"
    assert flash["allowed"] is True and flash["locked_reason"] == ""
    assert flash["key"] == "opencode-go|deepseek-v4.1-flash"
    assert flash["provider_name"] == "OpenCode Go"

    advanced = _row(view, "claude-opus-5-5")
    assert advanced["tier"] == "advanced" and advanced["plain"] == "Paling pintar"
    assert advanced["allowed"] is False and advanced["locked_reason"] == "Tersedia di paket Bisnis"

    # The plan's own default is the best model it may use: balanced on Pro, advanced on Bisnis.
    assert view["default_model"] == _row(view, "glm-5.3")["key"]
    assert view["plan"] == {"id": "pro", "name": "Pro", "allowed_tiers": ["fast", "balanced"], "default_model": view["default_model"]}
    bisnis = models_catalog.catalog_view(PROVIDERS, {"id": "bisnis", "name": "Bisnis"}, PLANS)
    assert bisnis["default_model"] == _row(bisnis, "claude-opus-5-5")["key"]
    assert all(m["allowed"] for m in bisnis["models"])


def test_catalog_view_nothing_allowed_has_no_default():
    view = models_catalog.catalog_view(PROVIDERS, {"id": "gratis", "name": "Gratis"}, PLANS)
    assert _row(view, "deepseek-v4.1-flash")["allowed"] is True
    assert all(m["allowed"] for m in view["models"] if m["tier"] == "fast")
    assert view["default_model"] == "opencode-go|deepseek-v4.1-flash"

    # A plan whose tiers allow none of the listed models still answers honestly instead of promising a default.
    only_advanced = [{"slug": "p", "name": "P", "models": ["glm-5.3"]}]
    empty = models_catalog.catalog_view(only_advanced, {"id": "gratis", "name": "Gratis"}, PLANS)
    assert empty["default_model"] is None and empty["models"][0]["locked_reason"] == "Tersedia di paket Pro"
    assert empty["providers"][0]["models_info"][0]["allowed"] is False


def test_labels_and_provider_brands_are_plain():
    assert models_catalog.model_label("deepseek-v4.1-flash") == "DeepSeek V4.1 Flash"
    assert models_catalog.model_label("anthropic/claude-haiku-5-5") == "Claude Haiku 5.5"
    assert models_catalog.model_label("qwen3.8-max") == "Qwen 3.8 Max"
    assert models_catalog.model_label("gpt-6-luna-900k") == "GPT 6 Luna 900K"
    assert models_catalog.provider_name("anthropic") == "Claude (Anthropic)"
    assert models_catalog.provider_name("openai-codex") == "GPT (OpenAI)"
    assert models_catalog.provider_name("unknown-route", "Nama Hermes") == "Nama Hermes"


def _login(monkeypatch):
    """Headers per person, with the session row stubbed: two accounts in one test stay two accounts."""
    users: dict[str, tuple[str, str]] = {}

    async def _load(payload):
        email, role = users[payload["sub"]]
        return {"id": payload["sub"], "email": email, "role": role, "name": payload["sub"], "is_active": True, "token_version": 0}

    monkeypatch.setattr(auth, "load_user_for_token", _load)

    def hdr(uid: str, email: str, role: str = "admin") -> dict:
        users[uid] = (email, role)
        return {"Authorization": f"Bearer {auth.create_token(uid, email, role=role, name=uid)}"}

    return hdr


@pytest.mark.anyio
async def test_catalog_works_for_a_workspace_with_no_employees(monkeypatch):
    """A fresh signup has nobody hired yet, and its first hire is chosen from this list: no 404."""
    settings.invalidate_model_cache()
    asked: list[str] = []

    async def fake_q1(sql, *_a, **_k):
        return None if "user_id = %s" in sql else {"id": "siti"}  # no bot of its own, then the server's builtin

    async def fake_q(*_a, **_k):
        return []

    async def fake_hermes(bot, method, path, **_kw):
        asked.append(bot)
        return Response(200, json={"model": "claude-opus-5", "provider": "anthropic", "providers": [
            {"slug": "opencode-go", "name": "OpenCode Go", "authenticated": True, "models": ["deepseek-v4.1-flash"]},
        ]})

    monkeypatch.setattr(db, "q1", fake_q1)
    monkeypatch.setattr(db, "q", fake_q)
    monkeypatch.setattr(settings.hermes, "call", fake_hermes)

    data = await settings.catalog("workspace-baru")
    assert asked == ["siti"]
    assert [p["slug"] for p in data["providers"]] == ["opencode-go"]
    # There is no profile of its own, so "Bawaan" names no model; the plan's default_model is the real answer.
    assert data["default"] == {"model": None, "provider": None, "reasoning_effort": None}
    view = models_catalog.catalog_view(data["providers"], {"id": "pro", "name": "Pro"}, PLANS)
    assert view["default_model"] == "opencode-go|deepseek-v4.1-flash"


@pytest.mark.anyio
async def test_catalog_still_says_when_the_installation_has_no_profile(monkeypatch):
    settings.invalidate_model_cache()

    async def no_bot(*_a, **_k):
        return None

    monkeypatch.setattr(db, "q1", no_bot)
    with pytest.raises(Exception) as e:
        await settings.catalog("workspace-baru")
    assert getattr(e.value, "status", None) == 404


@pytest.mark.anyio
async def test_models_endpoint_merges_the_plan_view(monkeypatch):
    hdr = _login(monkeypatch)("owner", "owner@usaha.id")

    async def fake_catalog(_uid, bot_id=None):
        return {"default": {"model": "deepseek-v4.1-flash", "provider": "opencode-go", "reasoning_effort": "medium"}, "providers": PROVIDERS}

    async def fake_plan(_uid):
        return {"id": "pro", "name": "Pro"}

    async def fake_q(_sql, *_a, **_k):
        return PLANS

    monkeypatch.setattr(settings, "catalog", fake_catalog)
    monkeypatch.setattr(engine, "get_plan", fake_plan)
    monkeypatch.setattr(db, "q", fake_q)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/api/models", headers=hdr)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["plan"]["id"] == "pro"
    assert body["default_model"] and isinstance(body["default_model"], str)
    assert {m["model"] for m in body["models"]} == set(PROVIDERS[0]["models"])
    assert all({"tier", "plain", "allowed", "locked_reason"} <= set(m) for m in body["models"])
    info = body["providers"][0]["models_info"]
    assert [i["id"] for i in info] == PROVIDERS[0]["models"]
    # The old keys stay for the existing screens.
    assert body["providers"][0]["models"] == PROVIDERS[0]["models"]
    assert body["default"]["model"] == "deepseek-v4.1-flash"


@pytest.mark.anyio
async def test_platform_tools_refuse_an_owner_but_not_the_platform_team(monkeypatch):
    monkeypatch.setattr(config, "PLATFORM_ADMIN_EMAILS", frozenset({"tim@pegawai.ai"}))
    login = _login(monkeypatch)
    owner = login("owner", "owner@usaha.id")
    team = login("team", "tim@pegawai.ai")

    async def email_of(_sql, uid, *_a, **_k):
        return {"email": {"owner": "owner@usaha.id", "team": "tim@pegawai.ai"}.get(uid, "")}

    monkeypatch.setattr(db, "q1", email_of)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        for path in ("/api/evaluations", "/api/evaluations/summary", "/api/tools", "/api/tools/integrations"):
            r = await client.get(path, headers=owner)
            assert r.status_code == 403, (path, r.status_code, r.text)
            assert r.json()["error"] == "Hanya tim Pegawai AI yang dapat membuka bagian ini."

        async def no_evaluations(_uid):
            return []

        monkeypatch.setattr(evaluations, "list_all", no_evaluations)
        r = await client.get("/api/evaluations", headers=team)
        assert r.status_code == 200 and r.json() == []


@pytest.mark.anyio
async def test_owner_keeps_ai_keys_and_an_employee_still_cannot(monkeypatch):
    async def saved(_uid, provider, body):
        return {"provider": provider, "status": "ok"}

    monkeypatch.setattr(ai_accounts, "save_api_key", saved)
    monkeypatch.setattr(config, "PLATFORM_ADMIN_EMAILS", frozenset({"tim@pegawai.ai"}))
    login = _login(monkeypatch)
    owner = login("owner", "owner@usaha.id", "admin")
    employee = login("emp", "emp@usaha.id", "member")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post("/api/ai-accounts/anthropic", json={"api_key": "sk-ant-api03-0123456789"}, headers=owner)
        assert r.status_code == 200 and r.json()["status"] == "ok"
        r2 = await client.post("/api/ai-accounts/anthropic", json={"api_key": "sk-ant-api03-0123456789"}, headers=employee)
        assert r2.status_code == 403
