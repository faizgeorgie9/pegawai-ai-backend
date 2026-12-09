"""Bot deletion side effects: recurring schedules follow the bot, and a failed hire leaves no profile dir."""
import asyncio
import logging

import pytest

from bff import bots, config, db, scheduler
from bff.errors import ApiError


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_delete_bot_cancels_its_recurring_schedules(monkeypatch):
    async def get_bot(_uid, _bid, **_kw):
        return {"id": "b1", "builtin": False}

    async def q1(_sql, *_p):
        return None

    async def q(sql, *_p):
        return [{"id": "s1"}, {"id": "s2"}] if "from schedules" in sql else []

    async def ex(_sql, *_p):
        return None

    async def noop(*_a, **_k):
        return None

    monkeypatch.setattr(bots, "get_bot", get_bot)
    monkeypatch.setattr(db, "q1", q1)
    monkeypatch.setattr(db, "q", q)
    monkeypatch.setattr(db, "ex", ex)
    monkeypatch.setattr(bots.groups, "remove_bot_from_groups", noop)
    monkeypatch.setattr(bots.settings, "invalidate_model_cache", lambda *a, **k: None)
    monkeypatch.setattr(bots, "_remove_profile", noop)

    deleted: list[tuple[str, str]] = []

    async def sched_delete(uid, sid):
        deleted.append((uid, sid))

    monkeypatch.setattr(scheduler, "delete", sched_delete)

    await bots.delete_bot("u1", "b1")
    await asyncio.sleep(0)  # let the background profile removal finish
    assert deleted == [("u1", "s1"), ("u1", "s2")]


def test_cleanup_removes_the_profile_dir_when_hermes_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "HERMES_HOME", tmp_path)
    pdir = tmp_path / "profiles" / "sarilayanan"
    pdir.mkdir(parents=True)
    (pdir / "USER.md").write_text("x", encoding="utf-8")

    def refuse(*_a, **_k):
        raise ApiError(502, "Mesin agen menolak perintah (kode 1)")

    monkeypatch.setattr(bots, "_hermes_cli", refuse)
    bots._cleanup("sarilayanan")
    assert not pdir.exists()


@pytest.mark.anyio
async def test_remove_profile_keeps_the_row_deleted_when_the_dir_is_already_gone(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "HERMES_HOME", tmp_path)

    def not_found(*_a, **_k):
        raise ApiError(502, "Mesin agen menolak perintah (kode 1)")

    restored: list[tuple] = []

    async def ex(_sql, *params):
        restored.append(params)

    monkeypatch.setattr(bots, "_hermes_cli", not_found)
    monkeypatch.setattr(db, "ex", ex)
    await bots._remove_profile("sudahhilang")
    assert restored == []  # no profile dir: the deletion reached its goal


@pytest.mark.anyio
async def test_remove_profile_restores_the_row_when_the_dir_remains(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "HERMES_HOME", tmp_path)
    (tmp_path / "profiles" / "masihada").mkdir(parents=True)

    def locked(*_a, **_k):
        raise ApiError(502, "Mesin agen menolak perintah (kode 1)")

    restored: list[tuple] = []

    async def ex(_sql, *params):
        restored.append(params)

    monkeypatch.setattr(bots, "_hermes_cli", locked)
    monkeypatch.setattr(db, "ex", ex)
    await bots._remove_profile("masihada")
    assert len(restored) == 1 and "Profil gagal dihapus" in restored[0][0]


# ---------- souls shipped with the release, not only the repo checkout ----------

def test_soul_reads_the_release_copy_when_the_configured_dir_is_missing(tmp_path, monkeypatch):
    """On the server the release only ships bff/ and templates/: <repo>/bots/souls does not exist.
    The copy inside bff/souls must be found, or hiring/renaming a builtin employee fails with 500."""
    (tmp_path / "bff" / "souls").mkdir(parents=True)
    (tmp_path / "bff" / "souls" / "rian.md").write_text(
        "# Rian — Copywriter, Tim Marketing\n\nKamu Rian, copywriter di Colorbox.\n", encoding="utf-8")
    monkeypatch.setattr(config, "SOULS_DIR", tmp_path / "missing" / "bots" / "souls")
    monkeypatch.setattr(config, "ROOT", tmp_path / "bff")

    soul = bots._soul("Budi Baru", "Penulis", "marketing", "rian", None)
    assert soul.startswith("# Budi Baru — Penulis, Colorbox")
    assert "Budi Baru, copywriter" in soul and "Kamu Rian" not in soul


def test_soul_falls_back_to_the_house_persona_when_no_file_exists(tmp_path, monkeypatch):
    """A builtin row from an older install may point at a template this release has no file for (bimo, meda, ...).
    Hiring it must still succeed, with the template's one-line description as the persona."""
    monkeypatch.setattr(config, "SOULS_DIR", tmp_path / "none")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    soul = bots._soul("Pegawai Uji", "Analis", "operasional", "meda", None)
    assert soul.startswith("# Pegawai Uji — Analis, Colorbox")
    assert bots.TEMPLATES["meda"] in soul


# ---------- edit / delete side effects ----------

@pytest.mark.anyio
async def test_persona_is_rejected_for_a_package_employee(monkeypatch):
    async def get_bot(_uid, _bid):
        return {"id": "b1", "builtin": False, "template_code": "CS-01", "name": "Sari", "role": "CS",
                "team": "cs", "color": "sky", "persona": "ringkas", "template": None, "model": None,
                "provider": None, "reasoning_effort": None}

    monkeypatch.setattr(bots, "get_bot", get_bot)
    with pytest.raises(ApiError) as e:
        await bots.update_bot("u1", "b1", {"persona": "Kamu bajak laut."})
    assert e.value.status == 400 and "peran bawaannya" in e.value.message


@pytest.mark.anyio
async def test_renaming_a_package_employee_updates_its_privilege_label(monkeypatch):
    async def get_bot(_uid, _bid):
        return {"id": "b1", "builtin": False, "template_code": "CS-01", "name": "Sari", "role": "CS",
                "team": "cs", "color": "sky", "persona": "ringkas", "template": None, "model": None,
                "provider": None, "reasoning_effort": None}

    async def view(_uid, _bid):
        return {}

    async def ex(_sql, *_p):
        return None

    registered: list[tuple] = []

    class Pkg:
        pass

    monkeypatch.setattr(bots, "get_bot", get_bot)
    monkeypatch.setattr(bots, "get_bot_view", view)
    monkeypatch.setattr(bots.db, "ex", ex)
    monkeypatch.setattr(bots.packages, "load_all", lambda: {"CS-01": Pkg()})
    monkeypatch.setattr(bots.packages, "register_privileges",
                        lambda slug, pkg, name, role, team: registered.append((slug, name, role, team)))
    await bots.update_bot("u1", "b1", {"name": "Sari Baru"})
    assert registered == [("b1", "Sari Baru", "CS", "cs")]


@pytest.mark.anyio
async def test_delete_bot_removes_its_skill_rows(monkeypatch):
    async def get_bot(_uid, _bid, **_kw):
        return {"id": "b1", "builtin": False}

    async def q1(_sql, *_p):
        return None

    async def q(_sql, *_p):
        return []

    done: list[str] = []

    async def ex(sql, *_p):
        done.append(sql)

    async def noop(*_a, **_k):
        return None

    monkeypatch.setattr(bots, "get_bot", get_bot)
    monkeypatch.setattr(db, "q1", q1)
    monkeypatch.setattr(db, "q", q)
    monkeypatch.setattr(db, "ex", ex)
    monkeypatch.setattr(bots.groups, "remove_bot_from_groups", noop)
    monkeypatch.setattr(bots.settings, "invalidate_model_cache", lambda *a, **k: None)
    monkeypatch.setattr(bots, "_remove_profile", noop)

    await bots.delete_bot("u1", "b1")
    await asyncio.sleep(0)
    assert any("delete from skill_files" in sql for sql in done)
    assert any("delete from skill_versions" in sql for sql in done)


@pytest.mark.anyio
async def test_create_bot_logs_the_real_cause_of_a_500(monkeypatch, caplog):
    """The user-facing 500 says only "Gagal membuat bot". Without the traceback the next failure on the
    server cannot be diagnosed (the 01:36 journal showed only the cleanup warning)."""
    async def get_plan(_uid):
        return {"max_bots": 10}

    async def q1(sql, *_p):
        return {"n": 0} if "count(*)::int" in sql else None

    async def noop_async(*_a, **_k):
        return None

    def noop(*_a, **_k):
        return None

    def boom(*_a, **_k):
        raise RuntimeError("disk penuh")

    monkeypatch.setattr(bots.engine, "get_plan", get_plan)
    monkeypatch.setattr(bots.db, "q1", q1)
    monkeypatch.setattr(bots, "_hermes_cli", noop)
    monkeypatch.setattr(bots, "_rewrite_key", noop)
    monkeypatch.setattr(bots, "_register_bridge", noop)
    monkeypatch.setattr(bots.ai_accounts, "sync_profile_credentials", noop_async)
    monkeypatch.setattr(bots, "_soul", boom)
    monkeypatch.setattr(bots, "_cleanup", noop)

    with caplog.at_level(logging.ERROR, logger="bff.bots"):
        with pytest.raises(ApiError) as e:
            await bots.create_bot("default", {"template": "rian", "name": "Tes", "role": "R", "team": "T"})
    assert e.value.status == 500
    assert any("buat bot" in rec.getMessage() and rec.exc_info for rec in caplog.records)


@pytest.mark.anyio
async def test_wait_served_gives_up_when_hermes_stays_slow(monkeypatch):
    """A profile the gateway never starts serving must fail with 504 after the deadline (the hire is then
    cleaned up by create_bot), never hang the request forever."""
    class Resp:
        status_code = 503

    async def slow(*_a, **_k):
        return Resp()

    async def no_sleep(*_a, **_k):
        return None

    clock = {"t": 0.0}

    def mono():
        clock["t"] += 3.0
        return clock["t"]

    monkeypatch.setattr(bots.hermes, "call", slow)
    monkeypatch.setattr(bots.asyncio, "sleep", no_sleep)
    monkeypatch.setattr(bots.time, "monotonic", mono)
    with pytest.raises(ApiError) as e:
        await bots._wait_served("lambat")
    assert e.value.status == 504 and "belum siap" in e.value.message


@pytest.mark.anyio
async def test_create_from_persona_writes_the_house_soul(tmp_path, monkeypatch):
    """The custom-persona path (no template) must write a SOUL with the owner's text; it is the only thing
    that makes the new employee behave as described."""
    monkeypatch.setattr(config, "HERMES_HOME", tmp_path)
    persona = "Kamu admin toko online saya. Jawab pelanggan dengan sopan dan singkat."

    def fake_cli(*args, **_kw):
        if args[:2] == ("profile", "create"):
            (tmp_path / "profiles" / args[2]).mkdir(parents=True)

    async def q1(sql, *params):
        if "count(*)::int" in sql:
            return {"n": 0}
        if "insert into bots" in sql:
            slug, uid, name, role, team, color, template, _persona, model, provider = params
            return {"id": slug, "name": name, "role": role, "team": team, "color": color, "builtin": False,
                    "template": template, "persona": _persona, "model": model, "provider": provider,
                    "reasoning_effort": None, "created_at": None, "delete_error": None, "template_code": None,
                    "package_meta": {}}
        return None

    async def noop_async(*_a, **_k):
        return None

    monkeypatch.setattr(bots, "_hermes_cli", fake_cli)
    monkeypatch.setattr(bots, "_rewrite_key", lambda *_a, **_k: None)
    monkeypatch.setattr(bots, "_register_bridge", lambda *_a, **_k: None)
    monkeypatch.setattr(bots.ai_accounts, "sync_profile_credentials", noop_async)
    monkeypatch.setattr(bots.harden, "harden", lambda *_a, **_k: None)
    monkeypatch.setattr(bots.harden, "verify", lambda *_a, **_k: [])
    monkeypatch.setattr(bots, "_wait_served", noop_async)
    async def plan(_u):
        return {"max_bots": 10}

    monkeypatch.setattr(bots.engine, "get_plan", plan)
    monkeypatch.setattr(bots.db, "q1", q1)
    monkeypatch.setattr(bots.db, "ex", noop_async)
    monkeypatch.setattr(bots.engine.hub, "publish", lambda *_a, **_k: None)

    created = await bots.create_bot("u1", {"name": "Pegawai Persona", "role": "Penulis", "team": "marketing",
                                           "color": "plain", "persona": persona})
    assert created["id"] == "pegawaipersona"
    soul = (tmp_path / "profiles" / "pegawaipersona" / "SOUL.md").read_text(encoding="utf-8")
    assert soul.startswith("# Pegawai Persona — Penulis, usaha Anda")
    assert "Colorbox" not in soul and persona in soul
    assert persona in soul
