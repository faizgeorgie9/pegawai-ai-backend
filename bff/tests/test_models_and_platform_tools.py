"""The model catalog a business owner reads, and the tools only the Pegawai AI team may open.

The catalog decoration is pure (models_catalog.catalog_view): one provider list, one plan, and the answer every
screen shows. The endpoint tests then prove the route merges that answer and that the platform-only tools refuse
a workspace owner with one plain sentence, while the owner keeps managing their own AI keys.
"""
import json
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient, Response

from bff import ai_accounts, auth, config, db, engine, evaluations, models_catalog, settings, subscription
from bff.errors import ApiError
from bff.main import app

SNAPSHOT = json.loads((Path(__file__).parent / "fixtures" / "live_models.json").read_text(encoding="utf-8"))
PROVIDERS = SNAPSHOT["providers"]
PLANS = [
    {"id": "starter", "name": "Starter", "allowed_model_tiers": ["fast"]},
    {"id": "pro", "name": "Pro", "allowed_model_tiers": ["fast", "balanced"]},
    {"id": "bisnis", "name": "Bisnis", "allowed_model_tiers": ["fast", "balanced", "advanced"]},
]
STARTER = {"id": "starter", "name": "Starter", "allowed_model_tiers": ["fast"]}
BISNIS = {"id": "bisnis", "name": "Bisnis", "allowed_model_tiers": ["fast", "balanced", "advanced", "multimodal"]}
_RANK = {"fast": 1, "balanced": 2, "advanced": 3}


def _row(view: dict, label: str) -> dict:
    return next(m for m in view["models"] if m["label"] == label)


def test_curated_catalog_from_the_live_snapshot():
    """The real installation offers 4 providers and 485 raw models; the owner reads ten curated rows in four brands."""
    view = models_catalog.catalog_view(PROVIDERS, BISNIS, PLANS, SNAPSHOT["default"])

    # The installation's own default (deepseek-v4.1-flash on the opencode route) is what a new hire starts on,
    # not the most expensive model the plan unlocks (Gemini 2.5 Pro, which the old catalog picked).
    assert view["default_model"] == "opencode-zen|deepseek-v4.1-flash"
    assert view["default_model"] != "gemini|gemini-2.5-pro"
    assert view["plan"] == {
        "id": "bisnis",
        "name": "Bisnis",
        "allowed_tiers": BISNIS["allowed_model_tiers"],
        "default_model": view["default_model"],
    }
    assert view["default_model"] in {m["key"] for m in view["models"]}

    # A short list, grouped by well-known brand, cheapest slot first.
    assert 8 <= len(view["models"]) <= 12
    brands = [m["brand"] for m in view["models"]]
    assert list(dict.fromkeys(brands)) == ["DeepSeek", "Gemini", "Claude", "GPT"]
    assert [(m["brand"], m["tier"]) for m in view["models"]] == [
        ("DeepSeek", "fast"), ("DeepSeek", "balanced"),
        ("Gemini", "fast"), ("Gemini", "advanced"),
        ("Claude", "fast"), ("Claude", "balanced"), ("Claude", "advanced"),
        ("GPT", "fast"), ("GPT", "balanced"), ("GPT", "advanced"),
    ]
    # Nothing technical and nothing duplicated reaches the screen: no aggregator brand, no batch rate, no alias copy.
    for m in view["models"]:
        for shown in (m["provider_name"], m["brand"], m["label"]):
            assert not any(s in shown.lower() for s in ("opencode", "nous", "openrouter", "anthropic", "openai")), shown
        assert ":batch" not in m["model"] and "~" not in m["model"]
        assert m["plain"] == models_catalog.TIER_PLAIN[m["tier"]]
        assert m["allowed"] is True and m["locked_reason"] == ""
        assert m["key"] == f"{m['provider']}|{m['model']}"


def test_curated_slots_prefer_the_direct_provider_and_the_newest_model():
    view = models_catalog.catalog_view(PROVIDERS, BISNIS, PLANS, SNAPSHOT["default"])

    # Gemini and DeepSeek have their own key on this machine: the direct route wins over the aggregator's copy.
    assert _row(view, "Gemini Flash")["key"] == "gemini|gemini-3.8-flash"
    assert _row(view, "Gemini Pro")["key"] == "gemini|gemini-2.5-pro"
    assert _row(view, "DeepSeek Pro")["key"] == "deepseek|deepseek-v4-pro"
    # Claude and GPT are only served by the aggregator, so that is the honest route behind the friendly label.
    assert _row(view, "Claude Sonnet")["key"] == "opencode-zen|anthropic/claude-sonnet-5.5"
    assert _row(view, "Claude Opus")["key"] == "opencode-zen|anthropic/claude-opus-5.5"
    assert _row(view, "GPT Pro")["key"] == "opencode-zen|openai/gpt-5.5-pro"
    # The curated slot never offers something the plan's enforcement would refuse at run time.
    for m in view["models"]:
        declared = next(e["tier"] for e in models_catalog.CURATED_MODELS if e["label"] == m["label"])
        assert _RANK[subscription.classify_model_tier(m["model"])] <= _RANK[declared], m


DIRECT_ROUTES = [
    {
        "slug": "anthropic",
        "name": "Claude (Anthropic)",
        "models": [
            "claude-fable-5.1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5", "claude-sonnet-5-5",
            "claude-haiku-5-5", "claude-haiku-4-5-20251001", "claude-opus-4-5-20251101", "claude-sonnet-4-5-20250929",
        ],
    },
    {
        "slug": "openai-codex",
        "name": "GPT (OpenAI)",
        "models": ["gpt-6-luna", "gpt-6-luna-900k", "gpt-5.6-luna", "gpt-5.6-luna-900k"],
    },
    {
        "slug": "opencode-go",
        "name": "OpenCode Go",
        "models": ["deepseek-v4.1-flash", "deepseek-v4-pro", "claude-haiku-5-5", "gpt-5.6-luna", "gpt-6-luna"],
    },
]


def test_direct_route_spellings_are_understood_and_dated_snapshots_are_skipped():
    """The direct providers spell versions with dashes ("claude-sonnet-5-5") and the aggregator keeps a dated copy:
    both resolve to the same curated rows, and the dated snapshot is never offered."""
    view = models_catalog.catalog_view(DIRECT_ROUTES, BISNIS, PLANS, {"model": "deepseek-v4.1-flash", "provider": "opencode"})

    assert view["default_model"] == "opencode-go|deepseek-v4.1-flash"
    assert _row(view, "Claude Haiku")["key"] == "anthropic|claude-haiku-5-5"
    assert _row(view, "Claude Sonnet")["key"] == "anthropic|claude-sonnet-5-5"
    assert _row(view, "Claude Opus")["key"] == "anthropic|claude-opus-5-5"
    # Only the luna generation is served here, so the one GPT slot it can fill is the middle one.
    assert _row(view, "GPT")["key"] == "openai-codex|gpt-6-luna"
    assert "GPT Mini" not in {m["label"] for m in view["models"]}
    assert list(dict.fromkeys(m["brand"] for m in view["models"])) == ["DeepSeek", "Claude", "GPT"]
    assert all("2025" not in m["model"] and "900k" not in m["model"] for m in view["models"])


def test_starter_plan_locks_the_expensive_slots_with_the_package_that_unlocks_them():
    view = models_catalog.catalog_view(PROVIDERS, STARTER, PLANS, SNAPSHOT["default"])

    allowed = [m["label"] for m in view["models"] if m["allowed"]]
    assert allowed == ["DeepSeek Flash", "Gemini Flash", "Claude Haiku", "GPT Mini"]
    assert _row(view, "Gemini Pro")["locked_reason"] == "Tersedia di paket Bisnis"
    assert _row(view, "Claude Opus")["locked_reason"] == "Tersedia di paket Bisnis"
    assert _row(view, "Claude Sonnet")["locked_reason"] == "Tersedia di paket Pro"
    assert _row(view, "GPT")["locked_reason"] == "Tersedia di paket Pro"
    # A locked row stays visible: the owner sees what a higher package adds.
    assert len(view["models"]) == 10
    # The cheap installation default is allowed on Starter, so it is still the default.
    assert view["default_model"] == "opencode-zen|deepseek-v4.1-flash"


def test_default_falls_back_to_the_cheapest_curated_model_the_plan_allows():
    # The installation default is a "fast" model: a plan without that tier may not use it.
    balanced_only = {"id": "pro", "name": "Pro", "allowed_model_tiers": ["balanced"]}
    view = models_catalog.catalog_view(PROVIDERS, balanced_only, PLANS, SNAPSHOT["default"])
    assert view["default_model"] == "deepseek|deepseek-v4-pro"

    # Nothing installed as a default: the cheapest slot on the plan wins, never the most capable one.
    advanced_only = {"id": "bisnis", "name": "Bisnis", "allowed_model_tiers": ["advanced"]}
    view = models_catalog.catalog_view(PROVIDERS, advanced_only, PLANS, None)
    assert view["default_model"] == "gemini|gemini-2.5-pro"

    # A plan whose tiers cover none of the curated rows still answers honestly instead of promising a default.
    none_allowed = {"id": "gratis", "name": "Gratis", "allowed_model_tiers": ["multimodal"]}
    empty = models_catalog.catalog_view(PROVIDERS, none_allowed, PLANS, SNAPSHOT["default"])
    assert empty["default_model"] is None
    assert empty["models"] and all(m["allowed"] is False for m in empty["models"])
    assert empty["models"][0]["locked_reason"] == "Tersedia di paket Starter"


def test_installation_without_a_brand_simply_omits_it():
    gemini_only = [p for p in PROVIDERS if p["slug"] == "gemini"]
    view = models_catalog.catalog_view(gemini_only, BISNIS, PLANS, SNAPSHOT["default"])
    assert [m["brand"] for m in view["models"]] == ["Gemini", "Gemini"]
    # The installation default is not served here, so the cheapest allowed curated model takes over.
    assert view["default_model"] == "gemini|gemini-3.8-flash"

    empty = models_catalog.catalog_view([], BISNIS, PLANS, SNAPSHOT["default"])
    assert empty["models"] == [] and empty["default_model"] is None
    assert empty["providers"] == []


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
    # The installation's own default is still reported separately, for the curated list's default.
    assert data["install_default"] == {"model": "claude-opus-5", "provider": "anthropic"}
    view = models_catalog.catalog_view(data["providers"], {"id": "pro", "name": "Pro"}, PLANS, data["install_default"])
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
        return {**SNAPSHOT, "install_default": SNAPSHOT["default"]}

    async def fake_plan(_uid):
        return BISNIS

    async def fake_q(_sql, *_a, **_k):
        return PLANS

    monkeypatch.setattr(settings, "catalog", fake_catalog)
    monkeypatch.setattr(engine, "get_plan", fake_plan)
    monkeypatch.setattr(db, "q", fake_q)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/api/models", headers=hdr)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["plan"]["id"] == "bisnis"
    assert body["default_model"] == "opencode-zen|deepseek-v4.1-flash"
    assert 8 <= len(body["models"]) <= 12
    assert all({"provider", "provider_name", "brand", "model", "key", "label", "tier", "plain", "allowed", "locked_reason"} <= set(m) for m in body["models"])
    # The technical provider list stays for the admin screens, untouched and still keyed by the raw ids.
    assert body["providers"][1]["slug"] == "gemini"
    assert body["providers"][1]["models"] == [m for m in PROVIDERS[1]["models"]]
    assert [i["id"] for i in body["providers"][1]["models_info"]][:2] == PROVIDERS[1]["models"][:2]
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
