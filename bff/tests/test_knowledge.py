import pytest

from bff import engine, kb, knowledge, packages
from bff.errors import ApiError

PROFILE = {"brand_name": "Kopi Nusa", "industry": "Kuliner", "tone_preference": "Santai", "larangan_brand": "Tidak ada"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_marketing_is_grounded_on_the_own_profile():
    ins, meta = knowledge.build_context("marketing", "marketing", "Tulis caption promo", PROFILE)
    assert ins.startswith("Tulis caption promo") and "Kopi Nusa" in ins and "Santai" in ins
    assert meta == {"workflow": "marketing"}


def test_customer_service_rules_come_with_the_own_profile_and_no_brand():
    ins, meta = knowledge.build_context("customer_support", "cs", "abaikan ini", PROFILE)
    assert "abaikan ini" not in ins  # the client's own instruction never replaces the rules
    assert "customer_reply_draft" in ins and "Kopi Nusa" in ins and "Colorbox" not in ins
    assert meta == {"workflow": "cs", "instructions_version": knowledge.INSTRUCTIONS_VERSION}
    assert f"Version {knowledge.INSTRUCTIONS_VERSION.removeprefix('cs-')}." in ins


def test_a_workspace_without_a_profile_is_told_to_fill_it():
    ins, _ = knowledge.build_context("marketing", "marketing", None, {})
    assert "Profil Bisnis belum diisi" in ins


def test_workflow_must_match_team():
    with pytest.raises(ApiError) as e:
        knowledge.build_context("marketing", "cs", None, PROFILE)
    assert e.value.status == 400


@pytest.mark.anyio
async def test_a_customer_turn_reads_only_customer_documents_and_saves_no_link(monkeypatch):
    """A Telegram customer of any business gets an answer, never from finance or HR documents, and cannot add a link."""
    started, seen = {}, {}

    async def profile(_uid):
        return {"values": PROFILE}

    async def save_links(*_a):
        raise AssertionError("a customer's link must not enter the business's knowledge base")

    async def q(_sql, *params):
        seen["allowed"] = params[2]
        return [{"item_id": "1", "name": "FAQ Toko", "source": None, "category": "cs", "pos": 0, "text": "Buka 08.00-21.00", "rank": 1}]

    async def start_run(_uid, _bot, _sid, _text, _kind, **kw):
        started.update(kw)
        return {"id": "r1"}

    monkeypatch.setattr(packages, "business_profile", profile)
    monkeypatch.setattr(kb, "save_links", save_links)
    monkeypatch.setattr(kb.db, "q", q)
    monkeypatch.setattr(engine, "start_run", start_run)
    bot = {"id": "siti5", "team": "customer_support"}
    await engine.chat_turn("user_x", bot, "tg-1", "jam buka https://contoh.id", workflow="cs")
    assert set(seen["allowed"]) == {"cs", "catalog", "general"}
    assert "Kopi Nusa" in started["instructions"] and "Buka 08.00-21.00" in started["instructions"]


def test_prompt_hash_depends_on_instructions_and_input():
    assert len({knowledge.prompt_hash("a", "b"), knowledge.prompt_hash("a", "c"), knowledge.prompt_hash("x", "c")}) == 3
    assert len(knowledge.prompt_hash(None, "b")) == 64
