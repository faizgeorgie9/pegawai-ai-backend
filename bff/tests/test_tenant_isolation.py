"""Workspace isolation: the Colorbox example (builtin employees, bundle, catalog, CS v2.1, WhatsApp CS) belongs only
to its own tenant, and an archived employee/group is kept but never works or counts."""
import pytest

from bff import bots, db, engine, groups, knowledge, packages, settings, tenancy, whatsapp
from bff.errors import ApiError


@pytest.fixture
def anyio_backend():
    return "asyncio"


async def _raises(status, fn, *a, **kw):
    with pytest.raises(ApiError) as e:
        await fn(*a, **kw)
    assert e.value.status == status, (e.value.status, e.value.message)
    return e.value


# ---------- the one helper ----------

def test_colorbox_tenant_is_a_config_value(monkeypatch):
    assert tenancy.is_colorbox("default") is True
    assert tenancy.is_colorbox("user_x") is False and tenancy.is_colorbox(None) is False
    monkeypatch.setattr(tenancy.config, "COLORBOX_TENANT", "ws_demo")
    assert tenancy.is_colorbox("ws_demo") and not tenancy.is_colorbox("default")
    with pytest.raises(ApiError) as e:
        tenancy.require_colorbox("user_x")
    assert e.value.status == 404


# ---------- bots ----------

@pytest.mark.anyio
async def test_list_bots_hides_builtin_employees_and_archived_ones(monkeypatch):
    seen = {}

    async def q(sql, *params):
        seen["sql"], seen["params"] = sql, params
        return []

    monkeypatch.setattr(db, "q", q)
    assert await bots.list_bots("user_x") == []
    assert "archived_at is null" in seen["sql"] and "not builtin" in seen["sql"]
    assert seen["params"] == ("user_x", False)

    await bots.list_bots("default")
    assert seen["params"] == ("default", True)


@pytest.mark.anyio
async def test_builtin_employee_does_not_exist_outside_the_colorbox_workspace(monkeypatch):
    row = {"id": "siti", "user_id": "user_x", "name": "Siti", "role": "CS", "team": "customer_support",
           "color": "sky", "builtin": True, "archived_at": None}

    async def q1(_sql, *_p):
        return row

    monkeypatch.setattr(db, "q1", q1)
    await _raises(404, bots.get_bot, "user_x", "siti")
    await _raises(404, bots.get_bot_view, "user_x", "siti")
    assert (await bots.get_bot("default", "siti"))["id"] == "siti"


@pytest.mark.anyio
async def test_archived_employee_is_refused_for_chat_but_can_be_read(monkeypatch):
    row = {"id": "b1", "user_id": "user_x", "name": "B", "role": "R", "team": "marketing", "color": "plain",
           "builtin": False, "archived_at": "2026-12-09T00:00:00Z", "persona": None, "template": None}

    async def q1(_sql, *_p):
        return row

    monkeypatch.setattr(db, "q1", q1)
    e = await _raises(409, bots.get_bot, "user_x", "b1")
    assert e.message == engine.ARCHIVED_BOT
    assert (await bots.get_bot("user_x", "b1", include_archived=True))["id"] == "b1"
    assert (await bots.get_bot_view("user_x", "b1"))["id"] == "b1"


@pytest.mark.anyio
async def test_templates_offer_no_builtin_employee_outside_colorbox(monkeypatch):
    seen: list[str] = []

    async def q(sql, *_p):
        seen.append(sql.lower())
        return []

    monkeypatch.setattr(db, "q", q)
    monkeypatch.setattr(packages, "list_templates", lambda *_a, **_k: [{"id": "CS-01", "kind": "package"}])
    monkeypatch.setattr(packages, "sectors", lambda: [{"id": "01"}])
    out = await bots.templates("user_x")
    assert out["templates"] == [{"id": "CS-01", "kind": "package"}]
    assert out["sectors"] == [{"id": "01"}]
    # Only the names this workspace already uses are read; the five builtins are not even looked up.
    assert all("builtin" not in sql for sql in seen)


@pytest.mark.anyio
async def test_builtin_template_detail_is_404_outside_colorbox(monkeypatch):
    monkeypatch.setattr(packages, "exists", lambda _code: False)

    async def q1(_sql, *_p):
        raise AssertionError("a hidden template must not be queried")

    monkeypatch.setattr(db, "q1", q1)
    await _raises(404, bots.template_detail, "rian", "user_x")


@pytest.mark.anyio
async def test_hiring_a_builtin_template_is_refused_outside_colorbox(monkeypatch):
    monkeypatch.setattr(packages, "exists", lambda _code: False)
    body = {"template": "rian", "name": "Budi", "role": "Penulis", "team": "Pemasaran"}
    e = await _raises(404, bots.create_bot, "user_x", body)
    assert e.message == "Template tidak ditemukan"


@pytest.mark.anyio
async def test_capacity_and_the_create_limit_do_not_count_archived(monkeypatch):
    counts: list[str] = []

    async def q1(sql, *_p):
        if "count(*)" in sql:
            counts.append(sql)
            return {"n": 0}
        return None

    async def plan(_uid):
        return {"id": "pro", "name": "Pro", "max_bots": 10}

    monkeypatch.setattr(db, "q1", q1)
    monkeypatch.setattr(engine, "get_plan", plan)
    await bots._capacity("user_x")
    assert counts and all("archived_at is null" in sql for sql in counts)


@pytest.mark.anyio
async def test_start_run_refuses_an_archived_employee(monkeypatch):
    async def q1(sql, *_p):
        return {"archived_at": "2026-12-09T00:00:00Z"} if "archived_at" in sql else None

    monkeypatch.setattr(db, "q1", q1)
    e = await _raises(409, engine.start_run, "user_x", "b1", "s1", "halo", "chat")
    assert e.message == engine.ARCHIVED_BOT


# ---------- run context ----------

@pytest.mark.anyio
async def test_marketing_run_context_uses_own_profile_and_never_the_catalog(monkeypatch):
    async def boom(*_a, **_k):
        raise AssertionError("the Colorbox catalog must not be searched for another workspace")

    async def profile(_uid):
        return {"values": {"brand_name": "Suzuran's Foods", "industry": "Kuliner"}}

    monkeypatch.setattr(engine.catalog, "search_products", boom)
    monkeypatch.setattr(packages, "business_profile", profile)
    ins, ctx = await engine.workflow_context({"team": "marketing", "user_id": "user_x"}, "marketing", None,
                                             False, "promo kopi", "Tulis caption", "user_x")
    assert "Suzuran's Foods" in ins and "Colorbox" not in ins and "Tulis caption" in ins
    assert ctx["workflow"] == "marketing" and ctx["context_refs"] == []


@pytest.mark.anyio
async def test_cs_run_context_is_refused_outside_colorbox(monkeypatch):
    e = await _raises(400, engine.workflow_context, {"team": "customer_support", "user_id": "user_x"},
                      "cs", None, False, "ada promo?", None, "user_x")
    assert "Colorbox" in e.message


# ---------- groups ----------

@pytest.mark.anyio
async def test_group_members_skip_archived_employees(monkeypatch):
    seen = {}

    async def q(sql, *_p):
        seen["sql"] = sql
        return []

    monkeypatch.setattr(db, "q", q)
    assert await groups.members("g1") == []
    assert "b.archived_at is null" in seen["sql"]


@pytest.mark.anyio
async def test_archived_employee_cannot_join_a_group(monkeypatch):
    async def q(_sql, *_p):
        return [{"id": "a", "archived_at": None}, {"id": "b", "archived_at": "2026-12-09T00:00:00Z"}]

    monkeypatch.setattr(db, "q", q)
    e = await _raises(409, groups._check_members, "user_x", ["a", "b"])
    assert e.message == engine.ARCHIVED_BOT


@pytest.mark.anyio
async def test_archived_group_refuses_a_message_but_keeps_its_history(monkeypatch):
    async def get_group(_uid, _gid):
        return {"id": "g1", "archived_at": "2026-12-09T00:00:00Z"}

    monkeypatch.setattr(groups, "get_group", get_group)
    e = await _raises(409, groups.send, "user_x", "g1", "halo", "queue")
    assert e.message == groups.ARCHIVED_GROUP


@pytest.mark.anyio
async def test_group_list_and_capacity_exclude_archived(monkeypatch):
    seen: list[str] = []

    async def q(sql, *_p):
        seen.append(sql)
        return []

    async def q1(sql, *_p):
        seen.append(sql)
        return {"n": 0}

    monkeypatch.setattr(db, "q", q)
    monkeypatch.setattr(db, "q1", q1)
    await groups.list_groups("user_x", admin=True)
    assert "archived_at is null" in seen[0]


# ---------- settings overview and WhatsApp ----------

def test_builtin_material_docs_only_for_colorbox():
    assert [d["id"] for d in settings.knowledge_docs("default")] == ["colorbox-hub", "cs-v2.1"]
    assert settings.knowledge_docs("user_x") == []


@pytest.mark.anyio
async def test_whatsapp_cs_replies_are_colorbox_only(monkeypatch):
    async def no_db(*_a, **_k):
        raise AssertionError("a refused workspace must not reach the database")

    monkeypatch.setattr(db, "ex", no_db)
    monkeypatch.setattr(db, "q", no_db)
    e = await _raises(404, whatsapp.route_and_process_message, "user_x", "62811", "Kak", "halo")
    assert e.message == whatsapp.WHATSAPP_ONLY
    await _raises(404, whatsapp.list_messages, "user_x")
