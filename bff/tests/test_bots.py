"""Bot deletion side effects: recurring schedules follow the bot, and a failed hire leaves no profile dir."""
import asyncio

import pytest

from bff import bots, config, db, scheduler
from bff.errors import ApiError


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_delete_bot_cancels_its_recurring_schedules(monkeypatch):
    async def get_bot(_uid, _bid):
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
