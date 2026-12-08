"""Queued group messages: 'Kirim sekarang' (steer) and the x (cancel). The tests marked `db` need TEST_DATABASE_URL (see test_scheduler.py)."""
import asyncio
import uuid

import pytest
from test_scheduler import make_group, with_db

from bff import engine, groups
from bff.errors import ApiError


@pytest.mark.parametrize("bad", [0, -3, "7", None, True, 1.5])
def test_message_id_must_be_a_positive_integer(bad):
    with pytest.raises(ApiError) as e:
        groups._check_message_id(bad)
    assert e.value.status == 404


async def queue_one(db, gid, text, status="queued"):
    m = await groups.post(gid, "user", text)
    await db.ex("insert into group_sends (id, group_id, message_id, status) values (%s, %s, %s, %s)", str(uuid.uuid4()), gid, m["id"], status)
    return m["id"]


@with_db
async def test_cancel_only_while_queued_and_only_for_the_owner(db):
    me, other = (f"u-{uuid.uuid4().hex[:8]}" for _ in range(2))
    gid = await make_group(db, me)
    mid, started = await queue_one(db, gid, "tunggu"), await queue_one(db, gid, "sudah jalan", "running")
    with pytest.raises(ApiError) as e:  # someone else's group is not found, nothing is deleted
        await groups.cancel_queued(other, gid, mid)
    assert e.value.status == 404
    assert await groups.cancel_queued(me, gid, mid) == {"deleted": True}
    assert not await db.q1("select 1 from group_messages where id = %s", mid)  # gone from the transcript too
    for m in (mid, started):  # already removed, or already picked up: friendly 409
        with pytest.raises(ApiError) as e:
            await groups.cancel_queued(me, gid, m)
        assert e.value.status == 409
    assert await db.q1("select 1 from group_messages where id = %s", started)


@with_db
async def test_steer_queued_reuses_the_steer_path(db):
    me = f"u-{uuid.uuid4().hex[:8]}"
    gid = await make_group(db, me)
    mid = await queue_one(db, gid, "arahkan ke teh")
    with pytest.raises(ApiError) as e:  # nothing is running: it will go out with the queue instead
        await groups.steer_queued(me, gid, mid)
    assert e.value.status == 409
    seen = []

    async def fake_steer(user_id, run_id, text):
        seen.append((run_id, text))
    orig = engine.steer
    engine.steer = fake_steer
    st = groups.SendState("s", me, run_id="run-1", bot="rian")
    groups.ACTIVE[gid] = st
    try:
        assert await groups.steer_queued(me, gid, mid) == {"steered": True}
    finally:
        engine.steer = orig
        groups.ACTIVE.pop(gid, None)
    assert seen == [("run-1", "User: arahkan ke teh")] and st.cancel_round
    cur = await db.q1("select last_message_id from group_cursors where group_id = %s and bot_id = 'rian'", gid)
    assert cur["last_message_id"] == mid


def _drain(q):
    out = []
    while not q.empty():
        out.append(q.get_nowait())
    return out


@with_db
async def test_group_frames_reach_only_the_owner_account(db):
    """A group message carries the conversation text: the shared `*` stream every account listens to must stay empty."""
    me = f"u-{uuid.uuid4().hex[:8]}"
    gid = await make_group(db, me)
    shared, mine = engine.hub.subscribe("*"), engine.hub.subscribe(f"user:{me}")
    try:
        await groups.post(gid, "user", "pelanggan saya minta refund")
        groups._typing(me, gid, "rian", True, phase="thinking")
        groups._group_event(me, gid, "running")
        assert _drain(shared) == []
        frames = _drain(mine)
    finally:
        engine.hub.unsubscribe("*", shared)
        engine.hub.unsubscribe(f"user:{me}", mine)
    assert [t for t, _ in frames] == ["group_message", "group_typing", "group_send"]
    assert frames[0][1]["message"]["text"] == "pelanggan saya minta refund"
    assert frames[1][1] == {"group_id": gid, "bot_id": "rian", "on": True, "phase": "thinking"}


def test_group_typing_and_reasoning_of_a_run_are_owner_scoped(monkeypatch):
    """The run stream's group frames (first delta, and the thinking read from the session) go to the run's account only."""
    async def no_io(*_a, **_k):
        return None
    monkeypatch.setattr(engine, "_flush", no_io)

    async def go():
        lv = engine.Live("run-1", "rian", "hermes-1", "group", "group-1", "grup-group-1-rian", user_id="me")
        shared, mine = engine.hub.subscribe("*"), engine.hub.subscribe("user:me")
        try:
            await engine._handle(lv, 1, {"event": "message.delta", "delta": "Halo"})
            await engine._emit_reasoning(lv, "menimbang harga", 1, persist=False)
            assert _drain(shared) == []
            return _drain(mine)
        finally:
            engine.hub.unsubscribe("*", shared)
            engine.hub.unsubscribe("user:me", mine)

    frames = asyncio.run(go(), loop_factory=asyncio.SelectorEventLoop)
    assert [(t, d["phase"] if t == "group_typing" else d["text"]) for t, d in frames] == [
        ("group_typing", "writing"), ("group_reasoning", "menimbang harga")]


@with_db
async def test_group_turn_grounds_each_bot_with_its_own_kb_permissions(db):
    """A finance document attached to the group message must never reach a CS/marketing member's turn."""
    from bff import kb
    me = f"u-{uuid.uuid4().hex[:8]}"
    gid = await make_group(db, me)
    item = await kb.ingest_file(me, "gaji-karyawan.txt", "Gaji pokok bulanan 7.500.000 dan pajak payroll.".encode())
    assert item["category"] == "finance"
    await groups.post(gid, "user", "tolong baca lampiran ini", kb_items=[item["id"]])
    seen = {}

    async def fake_start(user_id, bot_id, session_id, text, kind, group_id, ins):
        seen[bot_id] = ins or ""
        return {"id": f"run-{bot_id}"}

    async def fake_wait(run_id):
        return {"status": "completed", "output": "", "total_tokens": 1, "error": None}

    real_start, real_wait = engine.start_run, engine.wait_done
    engine.start_run, engine.wait_done = fake_start, fake_wait
    g = {"name": "Tim", "user_id": me}
    mems = await groups.members(gid)
    try:
        for bot in mems:
            await groups._turn(gid, groups.SendState("s", me), bot, g, mems)
    finally:
        engine.start_run, engine.wait_done = real_start, real_wait
    assert "7.500.000" not in seen["diana"] and "7.500.000" not in seen["rian"] and "7.500.000" not in seen["budi"]


# ---------- who answers: a group that holds a colleague ----------

async def _person(db, uid, name="Pemilik"):
    await db.ex("insert into users (id, name, plan_id) values (%s, %s, 'pro') on conflict (id) do nothing", uid, name)


async def _group_with_colleague(db, owner, colleague):
    gid = await make_group(db, owner)
    await _person(db, colleague, "Bimo")
    await db.ex("insert into group_human_members (group_id, user_id) values (%s, %s)", gid, colleague)
    return gid


def _silent_engine():
    """start_run/wait_done that never reach Hermes: every bot decides it has nothing to add."""
    async def start(user_id, bot_id, session_id, text, kind, group_id, ins):
        return {"id": f"run-{bot_id}"}

    async def silent(_run_id):
        return {"status": "completed", "output": "[SILENT]", "total_tokens": 1, "error": None}

    return start, silent


@with_db
async def test_a_group_holding_a_colleague_answers_only_when_a_message_names_a_bot(db):
    """One human member is enough (the owner is not stored): no bot turn until a bot is named, whoever posts."""
    me, bimo = (f"u-{uuid.uuid4().hex[:8]}" for _ in range(2))
    await _person(db, me)
    gid = await _group_with_colleague(db, me, bimo)
    asked = []

    async def turn(_gid, _st, bot, _g, _mems, mention_only=False):
        asked.append((bot["bot_id"], mention_only))
        return None

    real_turn = groups._turn
    groups._turn = turn
    try:
        for sender in (me, bimo):  # the owner and the colleague: "Halo" is for the room, not a job for the AI
            await groups._loop_body(gid, groups.SendState("s", me), [(1, "Halo")])
        assert asked == []
        await groups._loop_body(gid, groups.SendState("s", me), [(2, "@Rian tolong buat caption")])
    finally:
        groups._turn = real_turn
    assert asked == [("rian", True)]  # only the bot named, and it knows to answer only what it is asked


@with_db
async def test_send_waits_for_a_bot_name_whichever_person_posts(db):
    me, bimo = (f"u-{uuid.uuid4().hex[:8]}" for _ in range(2))
    await _person(db, me)
    gid = await _group_with_colleague(db, me, bimo)
    started = []

    async def quota(_uid):
        return None

    def start(*args, **kwargs):
        started.append(args)

    real_start, real_quota = groups._start_loop, engine.check_quota
    groups._start_loop, engine.check_quota = start, quota
    try:
        for sender, name in ((me, "Pemilik"), (bimo, "Bimo")):
            plain = await groups.send(me, gid, "Rapat besok jam 9 ya", "queue", sender={"id": sender, "name": name})
            assert plain["waiting_for_mention"] is True and started == []
        named = await groups.send(me, gid, "@Rian buat caption", "queue", sender={"id": bimo, "name": "Bimo"})
    finally:
        groups._start_loop, engine.check_quota = real_start, real_quota
    assert named.get("waiting_for_mention") is None and len(started) == 1


@with_db
async def test_ai_only_group_answers_every_message_as_before(db):
    me = f"u-{uuid.uuid4().hex[:8]}"
    await _person(db, me)
    gid = await make_group(db, me)  # no human members: the owner's own AI team
    asked = []

    async def turn(_gid, _st, bot, _g, _mems, mention_only=False):
        asked.append((bot["bot_id"], mention_only))
        return None

    real_turn = groups._turn
    groups._turn = turn
    try:
        await groups._loop_body(gid, groups.SendState("s", me), [(1, "Halo")])
    finally:
        groups._turn = real_turn
    assert asked == [("diana", False), ("rian", False), ("budi", False)]


@with_db
async def test_a_silent_bot_in_an_ai_only_group_never_shows_typing(db):
    """Vino's "mengetik" that ends in nothing: a bot in a group of AI employees only shows up when it writes."""
    me = f"u-{uuid.uuid4().hex[:8]}"
    await _person(db, me)
    gid = await make_group(db, me)
    start, silent = _silent_engine()
    real_start, real_wait = engine.start_run, engine.wait_done
    engine.start_run, engine.wait_done = start, silent
    q = engine.hub.subscribe(f"user:{me}")
    st = groups.SendState(str(uuid.uuid4()), me)
    mid = (await groups.post(gid, "user", "Halo", sender={"id": me, "name": "Pemilik"}))["id"]
    try:
        await groups._loop_body(gid, st, [(mid, "Halo")])
        frames = _drain(q)
    finally:
        engine.hub.unsubscribe(f"user:{me}", q)
        engine.start_run, engine.wait_done = real_start, real_wait
    typing = [d for t, d in frames if t == "group_typing"]
    assert not [d for d in typing if d["on"]], "a bot that stays silent must not show mengetik"
    assert st.turn_bot is None  # nothing is left on screen as typing
    assert not await db.q1("select 1 from group_messages where group_id = %s and author = 'bot'", gid)


@with_db
async def test_a_mentioned_bot_that_stays_silent_clears_its_typing(db):
    me, bimo = (f"u-{uuid.uuid4().hex[:8]}" for _ in range(2))
    await _person(db, me)
    gid = await _group_with_colleague(db, me, bimo)
    start, silent = _silent_engine()
    real_start, real_wait = engine.start_run, engine.wait_done
    engine.start_run, engine.wait_done = start, silent
    q = engine.hub.subscribe(f"user:{me}")
    st = groups.SendState(str(uuid.uuid4()), me)
    mid = (await groups.post(gid, "user", "@Rian halo", sender={"id": bimo, "name": "Bimo"}))["id"]
    try:
        await groups._loop_body(gid, st, [(mid, "@Rian halo")])
        frames = _drain(q)
    finally:
        engine.hub.unsubscribe(f"user:{me}", q)
        engine.start_run, engine.wait_done = real_start, real_wait
    typing = [d for t, d in frames if t == "group_typing"]
    assert [d["on"] for d in typing] == [True, True, False] and typing[-1]["bot_id"] == "rian"
    assert st.turn_bot is None
