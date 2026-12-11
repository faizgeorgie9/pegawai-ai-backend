"""The model catalog a business owner reads, and the tools only the Pegawai AI team may open.

The catalog decoration is pure (models_catalog.catalog_view): one provider list, one plan, and the answer every
screen shows. The brand-first tests prove only the four tested brands reach the owner, that names are formatted from
the real ids (never a hand-written table), that non-chat ids and duplicates are dropped, and that each brand offers
exactly three recommendations. The endpoint tests then prove the route merges that answer and that the platform-only
tools refuse a workspace owner with one plain sentence, while the owner keeps managing their own AI keys.
"""
import json
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient, Response

from bff import ai_accounts, auth, config, db, engine, evaluations, models_catalog, settings, subscription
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
_BRANDS = ["DeepSeek", "Gemini", "Claude", "GPT"]
_TIER_WORDS = ("Cepat & hemat", "Seimbang", "Paling pintar")


def _brand(view: dict, name: str) -> dict:
    return next(b for b in view["brands"] if b["brand"] == name)


def _row(view: dict, name: str) -> dict:
    return next(m for m in view["models"] if m["name"] == name)


def test_only_the_four_tested_brands_reach_the_owner():
    """The live installation serves 55 raw ids; the owner reads four brands, and every row is one of their chat models."""
    view = models_catalog.catalog_view(PROVIDERS, BISNIS, PLANS, SNAPSHOT["default"])

    assert [b["brand"] for b in view["brands"]] == _BRANDS
    assert [b["logo"] for b in view["brands"]] == ["deepseek", "gemini", "claude", "gpt"]
    assert 30 <= len(view["models"]) <= 60
    assert {m["brand"] for m in view["models"]} == set(_BRANDS)
    assert all(m["provider_name"] == m["brand"] for m in view["models"])
    for m in view["models"]:
        assert m["key"] == f"{m['provider']}|{m['model']}"
        assert m["name"].strip() and "\n" not in m["name"]
        assert ":batch" not in m["model"] and "~" not in m["model"]

    # Names are formatted from the real ids, so a family nobody listed by hand still reads properly.
    assert _row(view, "DeepSeek V4.1 Flash")["model"] == "deepseek-v4.1-flash"
    assert _row(view, "Claude Sonnet 5.5")["model"] == "anthropic/claude-sonnet-5.5"
    assert _row(view, "Gemini 2.5 Pro")["model"] == "gemini-2.5-pro"
    assert _row(view, "GPT 5.4 Mini")["model"] == "openai/gpt-5.4-mini"
    assert _row(view, "GPT 6.2 Astra Pro")["model"] == "openai/gpt-6.2-astra-pro"
    # No technical route and no untested brand leaks into a name the owner reads.
    for m in view["models"]:
        assert not any(word in m["name"].lower() for word in ("opencode", "openrouter", "nous", "qwen", "kimi"))


def test_open_weight_gemma_and_gpt_oss_are_not_sold_as_gemini_or_gpt():
    """Google's Gemma and OpenAI's gpt-oss are other products; they once filled a Gemini/GPT recommendation slot."""
    providers = PROVIDERS + [
        {"slug": "gemini", "name": "Gemini", "models": ["gemma-4-31b-it"]},
        {"slug": "opencode-zen", "name": "OpenCode Zen", "models": ["google/gemma-4-31b-it", "openai/gpt-oss-120b"]},
    ]
    view = models_catalog.catalog_view(providers, BISNIS, PLANS, SNAPSHOT["default"])

    every = [m["model"] for b in view["brands"] for m in b["models"] + b["recommended"]]
    assert every and not any("gemma" in m or "gpt-oss" in m for m in every)
    assert _row(view, "Gemini 2.5 Pro")["brand"] == "Gemini"


def test_no_tier_word_appears_anywhere_in_the_payload():
    view = models_catalog.catalog_view(PROVIDERS, STARTER, PLANS, SNAPSHOT["default"])
    blob = json.dumps(view, ensure_ascii=False)
    for word in _TIER_WORDS:
        assert word not in blob
    for m in view["models"]:
        assert "plain" not in m and "label" not in m
        assert set(m) >= {"key", "provider", "model", "name", "brand", "logo", "tier", "allowed", "locked_reason"}


def test_a_new_version_or_family_of_a_tested_brand_appears_without_a_code_change():
    providers = [
        {
            "slug": "anthropic",
            "name": "Claude (Anthropic)",
            "models": ["claude-sonnet-5-5", "claude-sonnet-5-6", "claude-fable-6"],
        },
        {
            "slug": "openai",
            "name": "GPT (OpenAI)",
            "models": ["gpt-6-luna", "gpt-7-titan-mini"],
        },
        {"slug": "opencode-zen", "name": "OpenCode Zen", "models": ["anthropic/claude-myth-7"]},
    ]
    view = models_catalog.catalog_view(providers, BISNIS, PLANS, None)

    names = [m["name"] for m in view["models"]]
    assert "Claude Fable 6" in names
    assert "Claude Sonnet 5.6" in names
    assert "Claude Myth 7" in names
    assert "GPT 7 Titan Mini" in names
    assert "GPT 6 Luna" in names
    assert [b["brand"] for b in view["brands"]] == ["Claude", "GPT"]


def test_non_chat_batch_and_alias_ids_never_reach_the_owner():
    providers = [
        {
            "slug": "opencode-zen",
            "name": "OpenCode Zen",
            "models": [
                "anthropic/claude-opus-5.5",
                "anthropic/claude-opus-5.5:batch",
                "~anthropic/claude-opus-latest",
                "openai/gpt-image-2",
                "openai/gpt-audio-mini",
                "openai/text-embedding-3-large",
                "openai/gpt-4o-tts",
                "google/lyria-3-music",
                "google/nano-banana-2",
                "openai/gpt-5-legal",
                "openai/gpt-5-guard",
                "~openai/gpt-6-latest",
            ],
        }
    ]
    view = models_catalog.catalog_view(providers, BISNIS, PLANS, None)

    assert [m["name"] for m in view["models"]] == ["Claude Opus 5.5"]
    assert [b["brand"] for b in view["brands"]] == ["Claude"]


def test_duplicates_collapse_to_the_direct_provider_and_the_undated_alias():
    providers = [
        {"slug": "anthropic", "name": "Claude (Anthropic)", "models": ["claude-sonnet-5-5", "claude-sonnet-5-5-20251001"]},
        {"slug": "opencode-zen", "name": "OpenCode Zen", "models": ["anthropic/claude-sonnet-5.5"]},
        {"slug": "openrouter", "name": "OpenRouter", "models": ["anthropic/claude-sonnet-5.5"]},
        {"slug": "deepseek", "name": "DeepSeek", "models": ["deepseek-v4-pro"]},
        {"slug": "opencode-go", "name": "OpenCode Go", "models": ["deepseek/deepseek-v4-pro-0813"]},
    ]
    view = models_catalog.catalog_view(providers, BISNIS, PLANS, None)

    sonnet = [m for m in view["models"] if m["name"] == "Claude Sonnet 5.5"]
    assert len(sonnet) == 1
    assert sonnet[0]["provider"] == "anthropic" and sonnet[0]["model"] == "claude-sonnet-5-5"
    pro = [m for m in view["models"] if m["name"] == "DeepSeek V4 Pro"]
    assert len(pro) == 1
    assert pro[0]["provider"] == "deepseek" and pro[0]["model"] == "deepseek-v4-pro"
    # The dated snapshot is not a second row and its date never shows in a name.
    assert not any("2025" in m["name"] for m in view["models"])


def test_each_brand_recommends_three_models_newest_per_tier_cheapest_first():
    view = models_catalog.catalog_view(PROVIDERS, BISNIS, PLANS, SNAPSHOT["default"])

    assert {b["brand"]: [m["name"] for m in b["recommended"]] for b in view["brands"]} == {
        "DeepSeek": ["DeepSeek V4.1 Flash", "DeepSeek V4 Pro", "DeepSeek R1"],
        "Gemini": ["Gemini 3.8 Flash", "Gemini 4 Argon", "Gemini 2.5 Pro"],
        "Claude": ["Claude Haiku 5.5", "Claude Sonnet 5.5", "Claude Opus 5.5"],
        "GPT": ["GPT 5.4 Mini", "GPT 6.2 Astra Pro", "GPT 5 Pro"],
    }
    for brand in view["brands"]:
        models = brand["models"]
        keys = {m["key"] for m in models}
        recs = brand["recommended"]
        assert len(recs) == 3 and len({m["key"] for m in recs}) == 3
        assert all(m["key"] in keys for m in recs)
        # One card per internal tier, cheapest first, and each is the newest model of that tier.
        assert [_RANK[m["tier"]] for m in recs] == [1, 2, 3]
        for card in recs:
            newest = next(m for m in models if m["tier"] == card["tier"])
            assert card["key"] == newest["key"]


def test_a_brand_with_an_empty_tier_still_gets_three_distinct_choices():
    providers = [{"slug": "deepseek", "name": "DeepSeek", "models": ["deepseek-chat", "deepseek-reasoner", "deepseek-v5-pro"]}]
    view = models_catalog.catalog_view(providers, BISNIS, PLANS, None)

    recs = view["brands"][0]["recommended"]
    assert len(recs) == 3
    assert len({m["key"] for m in recs}) == 3
    assert {m["tier"] for m in recs} == {"balanced", "advanced"}


def test_gemini_is_not_mistaken_for_a_mini_model():
    """The hint "mini" inside "gemini" used to make every Gemini a fast model, flattening its recommendations."""
    assert subscription.classify_model_tier("gemini-4-argon") == "balanced"
    assert subscription.classify_model_tier("gemini-3.8-flash") == "fast"
    assert subscription.classify_model_tier("gemini-2.5-pro") == "advanced"


def test_starter_locks_expensive_models_with_the_package_that_unlocks_them():
    view = models_catalog.catalog_view(PROVIDERS, STARTER, PLANS, SNAPSHOT["default"])

    assert all(m["tier"] == "fast" for m in view["models"] if m["allowed"])
    assert "DeepSeek V4.1 Flash" in {m["name"] for m in view["models"] if m["allowed"]}
    assert "Claude Haiku 5.5" in {m["name"] for m in view["models"] if m["allowed"]}
    assert _row(view, "DeepSeek V4 Pro")["locked_reason"] == "Tersedia di paket Pro"
    assert _row(view, "Claude Sonnet 5.5")["locked_reason"] == "Tersedia di paket Pro"
    assert _row(view, "Claude Opus 5.5")["locked_reason"] == "Tersedia di paket Bisnis"
    assert _row(view, "Gemini 2.5 Pro")["locked_reason"] == "Tersedia di paket Bisnis"
    for m in view["models"]:
        if m["allowed"]:
            assert m["locked_reason"] == ""
        else:
            assert m["locked_reason"].startswith("Tersedia di paket ")
    # A locked model stays visible: the owner sees what a higher package adds.
    assert all(len(b["recommended"]) == 3 for b in view["brands"])
    assert _brand(view, "Claude")["recommended"][2]["allowed"] is False
    # The cheap installation default is allowed on Starter, so it is still the default.
    assert view["default_model"] == "opencode-zen|deepseek-v4.1-flash"


def test_default_falls_back_to_the_cheapest_model_the_plan_allows():
    # The installation default is a "fast" model: a plan without that tier may not use it.
    balanced_only = {"id": "pro", "name": "Pro", "allowed_model_tiers": ["balanced"]}
    view = models_catalog.catalog_view(PROVIDERS, balanced_only, PLANS, SNAPSHOT["default"])
    assert view["default_model"] == "deepseek|deepseek-v4-pro"

    # Nothing installed as a default: the cheapest tier the plan allows wins, never the most capable one.
    advanced_only = {"id": "bisnis", "name": "Bisnis", "allowed_model_tiers": ["advanced"]}
    view = models_catalog.catalog_view(PROVIDERS, advanced_only, PLANS, None)
    assert view["default_model"] == "opencode-zen|deepseek/deepseek-r1-0528"

    # A plan whose tiers cover none of the brands still answers honestly instead of promising a default.
    none_allowed = {"id": "gratis", "name": "Gratis", "allowed_model_tiers": ["multimodal"]}
    empty = models_catalog.catalog_view(PROVIDERS, none_allowed, PLANS, SNAPSHOT["default"])
    assert empty["default_model"] is None
    assert empty["models"] and all(m["allowed"] is False for m in empty["models"])
    assert empty["models"][0]["locked_reason"] == "Tersedia di paket Starter"


def test_installation_without_a_brand_simply_omits_it():
    gemini_only = [p for p in PROVIDERS if p["slug"] == "gemini"]
    view = models_catalog.catalog_view(gemini_only, BISNIS, PLANS, SNAPSHOT["default"])
    assert [b["brand"] for b in view["brands"]] == ["Gemini"]
    # The installation default is not served here, so the cheapest allowed model takes over.
    assert view["default_model"] == "gemini|gemini-3.8-flash"

    empty = models_catalog.catalog_view([], BISNIS, PLANS, SNAPSHOT["default"])
    assert empty["brands"] == [] and empty["models"] == [] and empty["default_model"] is None
    assert empty["providers"] == []


def test_labels_and_provider_brands_are_formatted_from_the_real_id():
    assert models_catalog.model_label("deepseek-v4.1-flash") == "DeepSeek V4.1 Flash"
    assert models_catalog.model_label("deepseek-v4.1-flash-1017") == "DeepSeek V4.1 Flash"
    assert models_catalog.model_label("anthropic/claude-sonnet-5.5") == "Claude Sonnet 5.5"
    assert models_catalog.model_label("claude-sonnet-5-5") == "Claude Sonnet 5.5"
    assert models_catalog.model_label("claude-fable-6") == "Claude Fable 6"
    assert models_catalog.model_label("gemini-2.5-pro") == "Gemini 2.5 Pro"
    assert models_catalog.model_label("openai/gpt-5.4-mini") == "GPT 5.4 Mini"
    assert models_catalog.model_label("gpt-6-luna-900k") == "GPT 6 Luna 900K"
    assert models_catalog.model_label("openai/o3") == "O3"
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
    # The installation's own default is still reported separately, for the catalog's default.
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
    assert [b["brand"] for b in body["brands"]] == _BRANDS
    assert len(body["brands"][0]["recommended"]) == 3
    assert all({"provider", "brand", "logo", "model", "key", "name", "tier", "allowed", "locked_reason"} <= set(m) for m in body["models"])
    # The technical provider list stays for the admin screens, untouched and still keyed by the raw ids.
    assert body["providers"][1]["slug"] == "gemini"
    assert body["providers"][1]["models"] == [m for m in PROVIDERS[1]["models"]]
    assert [i["id"] for i in body["providers"][1]["models_info"]][:2] == PROVIDERS[1]["models"][:2]
    assert body["providers"][1]["models_info"][0]["name"] == "Gemini 2.5 Flash"
    assert "plain" not in body["providers"][1]["models_info"][0]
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
