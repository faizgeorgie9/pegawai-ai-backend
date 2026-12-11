"""Group engine (stage 3): bots talk in a group, driven by the BFF (Hermes has no group API)."""
import asyncio
import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from . import db, engine, kb, plan_schema, settings
from .engine import hub
from .errors import ApiError

MAX_ROUNDS = 3
MAX_BOT_MESSAGES = 10
SILENT = "[SILENT]"
# An archived group is kept (history, settings) but not working until the workspace activates it again.
ARCHIVED_GROUP = "Grup ini sedang diarsipkan. Aktifkan lagi dari Pengaturan > Paket."


@dataclass
class SendState:
    send_id: str
    user_id: str
    task: asyncio.Task | None = None
    run_id: str | None = None
    bot: str | None = None
    turn_bot: str | None = None  # bot whose turn is on screen (from "thinking" until its message is posted)
    stopped: bool = False
    cancel_round: bool = False


ACTIVE: dict[str, SendState] = {}  # group id -> running send
_ORIG_DB_Q = db.q


# ---------- groups CRUD ----------

async def get_group(user_id: str, gid: str, viewer_id: str | None = None, admin: bool = True) -> dict:
    """One group of this workspace. `viewer_id` + `admin=False` is the employee rule: a group they do not belong to
    does not exist for them (404, like any other foreign row). Internal callers (scheduler, tasks) pass neither."""
    g = await db.q1("select * from groups where id = %s and user_id = %s and deleted_at is null", gid, user_id)
    if not g:
        raise ApiError(404, "Grup tidak ditemukan")
    if not admin and viewer_id and not await db.q1(
            "select 1 as x from group_human_members where group_id = %s and user_id = %s", gid, viewer_id):
        raise ApiError(404, "Grup tidak ditemukan")
    return g


async def members(gid: str) -> list[dict]:
    """The AI employees in a group. An archived (or deleted) employee is kept in its group row but never takes a turn."""
    return await db.q("select gm.bot_id, gm.position, b.name, b.role, b.team, b.color from group_members gm "
                      "join bots b on b.id = gm.bot_id where gm.group_id = %s "
                      "and b.deleted_at is null and b.archived_at is null order by gm.position", gid)


def ensure_active(g: dict) -> dict:
    """A live action (send, schedule, new turn) refuses an archived group; reading its history stays possible."""
    if g.get("archived_at"):
        raise ApiError(409, ARCHIVED_GROUP)
    return g


async def human_members(gid: str) -> list[dict]:
    """The people in a group, with the name their message shows."""
    return await db.q("select h.user_id as id, u.name, u.role from group_human_members h "
                      "join users u on u.id = h.user_id where h.group_id = %s and u.is_active order by u.name", gid)


def _mention_only(humans: list[dict]) -> bool:
    """The one rule for "the AI employees answer only when named": a group that holds a colleague.
    The owner and admins see every group without being stored as members, so any human row makes the room a
    conversation between people — the rule applies to every poster, the owner included."""
    return bool(humans)


async def group_view(g: dict) -> dict:
    gid = str(g["id"])
    humans = await human_members(gid)
    return {"id": g["id"], "name": g["name"], "created_at": g["created_at"],
            "members": await members(gid), "humans": humans,
            "mention_only": _mention_only(humans),
            "running": gid in ACTIVE}


async def _check_members(user_id: str, bot_ids) -> list[str]:
    if not isinstance(bot_ids, list) or not all(isinstance(b, str) for b in bot_ids):
        raise ApiError(400, "Daftar anggota tidak valid")
    ids = list(dict.fromkeys(bot_ids))
    if not 2 <= len(ids) <= 6:
        raise ApiError(400, "Grup harus punya 2 sampai 6 anggota")
    rows = await db.q("select id, archived_at from bots where user_id = %s and deleted_at is null and id = any(%s)",
                      user_id, ids)
    found = {r["id"] for r in rows}
    if found != set(ids):
        raise ApiError(400, "Ada anggota yang tidak ditemukan")
    if any(r.get("archived_at") for r in rows):
        raise ApiError(409, engine.ARCHIVED_BOT)
    return ids


def _check_name(name) -> str:
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 60:
        raise ApiError(400, "Nama grup wajib diisi (maksimal 60 karakter)")
    return name.strip()


async def _check_humans(user_id: str, user_ids) -> list[str]:
    """People a group may contain: active members of this workspace (never another business's account)."""
    if user_ids is None:
        return []
    if not isinstance(user_ids, list) or not all(isinstance(u, str) for u in user_ids):
        raise ApiError(400, "Daftar anggota tidak valid")
    ids = list(dict.fromkeys(user_ids))
    if not ids:
        return []
    w = await db.q1("select id from workspaces where tenant_user_id = %s", user_id)
    if not w:
        raise ApiError(409, "Ruang kerja belum siap. Muat ulang halaman lalu coba lagi.")
    found = await db.q("select id from users where workspace_id = %s and is_active and id = any(%s)", w["id"], ids)
    if len(found) != len(ids):
        raise ApiError(400, "Ada anggota yang tidak ditemukan")
    return ids


async def _set_humans(gid: str, ids: list[str]) -> None:
    await db.ex("delete from group_human_members where group_id = %s and user_id <> all(%s)",
                gid, ids or [""])
    for uid in ids:
        await db.ex("insert into group_human_members (group_id, user_id) values (%s, %s) on conflict do nothing",
                    gid, uid)


async def _set_members(gid: str, ids: list[str]) -> None:
    await db.ex("delete from group_members where group_id = %s and bot_id <> all(%s)", gid, ids)
    for pos, b in enumerate(ids):
        await db.ex("insert into group_members (group_id, bot_id, position) values (%s, %s, %s) "
                    "on conflict (group_id, bot_id) do update set position = excluded.position", gid, b, pos)


async def create_group(user_id: str, name, bot_ids, human_ids=None) -> dict:
    name, ids = _check_name(name), await _check_members(user_id, bot_ids)
    humans = await _check_humans(user_id, human_ids)
    plan = await engine.get_plan(user_id)
    n = (await db.q1("select count(*)::int as n from groups where user_id = %s and deleted_at is null "
                     "and archived_at is null", user_id))["n"]
    if n >= plan["max_groups"]:
        raise ApiError(402, "Batas jumlah grup di paket Anda tercapai. Hapus grup yang tidak dipakai, atau hubungi tim AITopTrends untuk menaikkan paket.", upgrade=True)
    gid = str(uuid.uuid4())
    await db.ex("insert into groups (id, user_id, name) values (%s, %s, %s)", gid, user_id, name)
    await _set_members(gid, ids)
    await _set_humans(gid, humans)
    return await group_view(await get_group(user_id, gid))


async def update_group(user_id: str, gid: str, name, bot_ids, human_ids=None) -> dict:
    await get_group(user_id, gid)
    if name is not None:
        await db.ex("update groups set name = %s where id = %s", _check_name(name), gid)
    if bot_ids is not None:
        await _set_members(gid, await _check_members(user_id, bot_ids))
    if human_ids is not None:
        await _set_humans(gid, await _check_humans(user_id, human_ids))
    return await group_view(await get_group(user_id, gid))


async def delete_group(user_id: str, gid: str) -> None:
    await get_group(user_id, gid)
    if gid in ACTIVE:
        await stop(user_id, gid)
    await db.ex("update groups set deleted_at = now() where id = %s", gid)


async def list_groups(user_id: str, viewer_id: str | None = None, admin: bool = True) -> list[dict]:
    """The workspace's groups. An employee sees the groups they belong to; the owner and admins see all."""
    if admin or not viewer_id:
        rows = await db.q("select * from groups where user_id = %s and deleted_at is null and archived_at is null "
                          "order by created_at", user_id)
    else:
        rows = await db.q("select * from groups g where g.user_id = %s and g.deleted_at is null and g.archived_at is null "
                          "and exists (select 1 from group_human_members h where h.group_id = g.id and h.user_id = %s) "
                          "order by g.created_at", user_id, viewer_id)
    if not rows:
        return []
    if db.q is not _ORIG_DB_Q:
        return list(await asyncio.gather(*(group_view(g) for g in rows)))
    gids = [str(g["id"]) for g in rows]
    all_members, all_humans = await asyncio.gather(
        db.q(
            "select gm.group_id::text as gid, gm.bot_id, gm.position, b.name, b.role, b.team, b.color "
            "from group_members gm join bots b on b.id = gm.bot_id "
            "where gm.group_id = any(%s::uuid[]) and b.deleted_at is null and b.archived_at is null "
            "order by gm.group_id, gm.position",
            gids,
        ),
        db.q(
            "select h.group_id::text as gid, h.user_id as id, u.name, u.role "
            "from group_human_members h join users u on u.id = h.user_id "
            "where h.group_id = any(%s::uuid[]) and u.is_active order by h.group_id, u.name",
            gids,
        ),
    )
    by_bot: dict[str, list[dict]] = {}
    for m in all_members:
        by_bot.setdefault(str(m.get("gid") or m.get("group_id") or ""), []).append(
            {k: v for k, v in m.items() if k not in ("gid", "group_id")}
        )
    by_human: dict[str, list[dict]] = {}
    for h in all_humans:
        by_human.setdefault(str(h.get("gid") or h.get("group_id") or ""), []).append(
            {k: v for k, v in h.items() if k not in ("gid", "group_id")}
        )
    out: list[dict] = []
    for g in rows:
        gid = str(g["id"])
        humans = by_human.get(gid, [])
        out.append({
            "id": g["id"],
            "name": g["name"],
            "created_at": g["created_at"],
            "members": by_bot.get(gid, []),
            "humans": humans,
            "mention_only": _mention_only(humans),
            "running": gid in ACTIVE,
        })
    return out


async def list_messages(user_id: str, gid: str, before: int | None, limit: int,
                        viewer_id: str | None = None, admin: bool = True) -> list[dict]:
    await get_group(user_id, gid, viewer_id, admin)
    limit = max(1, min(limit, 200))
    rows = await db.q("select * from (select id, group_id, author, bot_id, text, run_id, created_at, sender_id, "
                      "sender_name from group_messages "
                      "where group_id = %s and (%s::bigint is null or id < %s) order by id desc limit %s) t order by id",
                      gid, before, before, limit)
    return await with_tasks(await with_plans(rows))


async def with_tasks(rows: list[dict]) -> list[dict]:
    """Adds `task` {id, title} to a bot message whose run worked on a task or created one with the task tools (the chat shows a link chip)."""
    ids = [str(r["run_id"]) for r in rows if r["author"] == "bot" and r["run_id"]]
    if not ids:
        return rows
    found = {r["rid"]: r for r in await db.q(
        "select r.id::text as rid, t.id::text as id, t.title from runs r join tasks t on t.id = r.task_id where r.id::text = any(%s) "
        "union select t.source_ref->>'run_id', t.id::text, t.title from tasks t where t.source_ref->>'run_id' = any(%s)", ids, ids)}
    return [{**r, "task": {"id": found[str(r["run_id"])]["id"], "title": found[str(r["run_id"])]["title"]}} if r["run_id"] and str(r["run_id"]) in found else r
            for r in rows]


async def with_plans(rows: list[dict]) -> list[dict]:
    """Adds `plan` to a bot message that ends with a valid plan block (see plan_schema): the plan, its errors never. `plan` has
    `task_id` (the plan task, null until there is one) and `state` (pending | approved | cancelled | replaced).
    Invalid or absent: the message is plain text."""
    found = {}
    for r in rows:
        if r["author"] == "bot":
            p, _ = plan_schema.parse(r["text"])
            if p:
                found[r["id"]] = p
    mine = {r["mid"]: r for r in await db.q(
        "select id, status, outcome, source_ref, source_ref->>'message_id' as mid from tasks where kind = 'plan' and "
        "source_ref->>'message_id' = any(%s)", [str(i) for i in found])} if found else {}
    return [{**r, "plan": {**found[r["id"]], "task_id": str(mine[str(r["id"])]["id"]) if str(r["id"]) in mine else None,
                           "state": plan_state(mine.get(str(r["id"])))}} if r["id"] in found else r for r in rows]


def plan_state(t: dict | None) -> str:
    """What a plan card says, from the plan's task row: pending (also when there is no task yet), approved, cancelled, replaced."""
    if not t or t["status"] == "review":
        return "pending"
    if t["status"] == "archived" and t["outcome"] == "cancelled":
        return "replaced" if t["source_ref"].get("replaced") else "cancelled"
    return "approved"


async def remove_bot_from_groups(bot_id: str) -> None:
    await db.ex("delete from group_members where bot_id = %s", bot_id)


# ---------- messages ----------

async def post(gid: str, author: str, text: str, bot_id: str | None = None, run_id=None, send_id=None,
               kb_items: list[str] | None = None, sender: dict | None = None, *,
               source_channel: str | None = None, source_chat_id: int | None = None,
               source_thread_id: int | None = None) -> dict:
    """Append one message. `sender` ({id, name}) is the person behind a human message, so the group shows who wrote it."""
    sender = sender or {}
    row = await db.q1("insert into group_messages (group_id, author, bot_id, text, run_id, send_id, kb_items, sender_id, sender_name) "
                      "values (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
                      "returning id, group_id, author, bot_id, text, run_id, created_at, sender_id, sender_name",
                      gid, author, bot_id, text, run_id, send_id, kb_items or None,
                      sender.get("id"), sender.get("name"))
    row = (await with_plans([row]))[0]
    if "plan" in row:  # a valid plan becomes a task waiting for approval (Papan Tugas)
        from . import tasks  # lazy: tasks imports groups
        await tasks.plan_posted(gid, row)
        row = (await with_plans([row]))[0]
    row = (await with_tasks([row]))[0]
    # A message carries the conversation's text: it goes to the group's owner only, never on the shared `*` stream
    # every account subscribes to (the account event stream listens to both keys, see main.events).
    owner = await db.q1("select user_id from groups where id = %s", gid)
    if owner:
        hub.publish(f"user:{owner['user_id']}", "group_message", {"group_id": gid, "message": row})
    if author in ("bot", "user"):
        from . import group_sync  # lazy: group_sync imports groups
        await group_sync.mirror_to_external(
            gid,
            author,
            text,
            bot_id=bot_id,
            sender=sender,
            source_channel=source_channel,
            source_chat_id=source_chat_id,
            source_thread_id=source_thread_id,
        )
    return row


def _typing(uid: str, gid: str, bot_id: str, on: bool, **extra) -> None:
    hub.publish(f"user:{uid}", "group_typing", {"group_id": gid, "bot_id": bot_id, "on": on, **extra})


async def live(user_id: str, gid: str, viewer_id: str | None = None, admin: bool = True) -> dict:
    """The turn on screen right now, so a reloaded page can follow it: its run stream carries text and steps."""
    await get_group(user_id, gid, viewer_id, admin)
    st = ACTIVE.get(gid)
    if not st or not st.turn_bot:
        return {"turn": None}
    return {"turn": {"bot_id": st.turn_bot, "run_id": st.run_id}}


def _group_event(uid: str, gid: str, status: str) -> None:
    hub.publish(f"user:{uid}", "group_send", {"group_id": gid, "status": status})


# ---------- send ----------

async def send(user_id: str, gid: str, text, mode: str, kb_items=None, sender: dict | None = None, *,
               source_channel: str | None = None, source_chat_id: int | None = None,
               source_thread_id: int | None = None) -> dict:
    """A person posts in a group. In a group that holds a colleague, the AI employees answer only when the
    message names one — whoever posts, the owner included. A group of the AI employees alone behaves as it always has."""
    g = ensure_active(await get_group(user_id, gid))
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 4000:
        raise ApiError(400, "Pesan wajib diisi (maksimal 4000 karakter)")
    if mode not in ("queue", "steer"):
        raise ApiError(400, "Mode harus queue atau steer")
    mems = await members(gid)
    if len(mems) < 2:
        raise ApiError(409, "Grup ini belum punya cukup anggota")
    text = text.strip()
    restricted = _mention_only(await human_members(gid))
    if gid not in ACTIVE:
        await engine.check_quota(user_id)  # refuse up front, with the upgrade hint
    attached = await kb.owned_ids(user_id, kb_items)
    saved = await kb.save_links(user_id, text)  # links the message asks to save are ingested before the bots read it
    msg = await post(gid, "user", text, kb_items=attached, sender=sender,
                     source_channel=source_channel, source_chat_id=source_chat_id, source_thread_id=source_thread_id)
    if saved:  # a system line: the user sees the result inline and the bots read it as context (see _turn)
        await post(gid, "system", kb.saved_note(saved), sender=None)
    if restricted and not _mentioned(text, mems):
        # A room with colleagues: the message is for them, not a job for the AI employees.
        return {"message": msg, "queued": False, "waiting_for_mention": True}
    st = ACTIVE.get(gid)
    if st is None:
        _start_loop(user_id, gid, [(msg["id"], text)])
        return {"message": msg, "queued": False}
    await db.ex("insert into group_sends (id, group_id, message_id, status) values (%s, %s, %s, 'queued')",
                str(uuid.uuid4()), gid, msg["id"])
    if mode == "steer":
        await _steer_now(user_id, gid, st, msg["id"], text)
    return {"message": msg, "queued": True}


async def _steer_now(user_id: str, gid: str, st: SendState, message_id: int, text: str) -> None:
    """Hand a message to the bot that is working right now, in the middle of its run."""
    st.cancel_round = True
    if st.run_id and st.bot:
        try:
            await engine.steer(user_id, st.run_id, f"User: {text}")
            await db.ex("insert into group_cursors (group_id, bot_id, last_message_id) values (%s, %s, %s) "
                        "on conflict (group_id, bot_id) do update set last_message_id = greatest("
                        "group_cursors.last_message_id, excluded.last_message_id)", gid, st.bot, message_id)
        except ApiError:
            pass  # run just finished: the message waits for the next loop like a queued one


def _check_message_id(message_id) -> int:
    if isinstance(message_id, bool) or not isinstance(message_id, int) or message_id < 1:
        raise ApiError(404, "Pesan tidak ditemukan")
    return message_id


TOO_LATE = "Pesan ini sudah dibaca agen, jadi tidak bisa diubah lagi."


async def steer_queued(user_id: str, gid: str, message_id: int) -> dict:
    """'Kirim sekarang' on a message waiting in the queue: same steer as sending with Ctrl+Enter."""
    await get_group(user_id, gid)
    mid = _check_message_id(message_id)
    row = await db.q1("select gm.text from group_sends gs join group_messages gm on gm.id = gs.message_id "
                      "where gs.group_id = %s and gs.message_id = %s and gs.status = 'queued' and gm.author = 'user'", gid, mid)
    st = ACTIVE.get(gid)
    if not row or st is None:
        raise ApiError(409, TOO_LATE)
    await _steer_now(user_id, gid, st, mid, row["text"])
    return {"steered": True}


async def cancel_queued(user_id: str, gid: str, message_id: int) -> dict:
    """The x on a queued message: removes it from the queue and from the transcript, in one statement, only while still queued."""
    await get_group(user_id, gid)
    mid = _check_message_id(message_id)
    gone = await db.q("with d as (delete from group_sends where group_id = %s and message_id = %s and status = 'queued' returning message_id) "
                      "delete from group_messages where group_id = %s and author = 'user' and id in (select message_id from d) returning id",
                      gid, mid, gid)
    if not gone:
        raise ApiError(409, TOO_LATE)
    return {"deleted": True}


def _start_loop(user_id: str, gid: str, msgs: list[tuple[int, str]]) -> None:
    st = SendState(str(uuid.uuid4()), user_id)
    ACTIVE[gid] = st
    st.task = asyncio.create_task(_run_loop(gid, st, msgs))


async def stop(user_id: str, gid: str, viewer_id: str | None = None, admin: bool = True) -> dict:
    await get_group(user_id, gid, viewer_id, admin)
    st = ACTIVE.get(gid)
    await db.ex("delete from group_sends where group_id = %s and status = 'queued'", gid)
    if st:
        st.stopped = True
        if st.run_id:
            try:
                await engine.stop(user_id, st.run_id)
            except ApiError:
                pass
    return {"stopping": bool(st)}


def _instructions(group_name: str, mems: list[dict], today: str | None = None, mention_only: bool = False) -> str:
    roster = "; ".join(f"{m['name']} ({m['role']})" for m in mems)
    return (f"Kamu sedang berdiskusi di grup \"{group_name}\". Anggota grup: {roster}.\n"
            + (f"Hari ini: {today}.\n" if today else "") +
            "Balas singkat sesuai peranmu.\n"
            + ("Grup ini juga berisi rekan kerja manusia; balas hanya karena permintaan yang menyebut namamu.\n"
               if mention_only else "")
            + f"Jika tidak ada yang perlu kamu tambahkan, balas persis {SILENT}.\n"
            "Sebut @nama untuk meminta anggota lain.\n"
            "Jangan mengulang pesan anggota lain.\n"
            "Jika diminta menyusun rencana konten beberapa hari: tulis satu ringkasan singkat, lalu akhiri pesanmu dengan satu blok ```json "
            "berformat {\"plan\":{\"title\":\"...\",\"days\":[{\"date\":\"YYYY-MM-DD\",\"theme\":\"...\",\"products\":[\"...\"],"
            "\"brief\":\"...\",\"time\":\"09:00\"}]}} (tanggal berurutan, maksimal 14 hari). Jangan menyebut @nama lain di pesan yang berisi rencana; "
            "pengguna akan menyetujuinya dulu.")


def _mentioned(text: str, mems: list[dict]) -> set[str]:
    """Bots named with @: by display name ("@Rian", "@Budi Santoso") or by slug ("@rian"), case-insensitive."""
    tokens = {t.lower() for t in re.findall(r"@(\w+)", text)}
    low = (text or "").lower()
    out = set()
    for m in mems:
        name = (m.get("name") or "").strip().lower()
        if m["bot_id"] in tokens or (name and name.split()[0] in tokens) or (name and f"@{name}" in low):
            out.add(m["bot_id"])
    return out


async def _turn(gid: str, st: SendState, bot: dict, g: dict, mems: list[dict], mention_only: bool = False) -> dict | None:
    """One bot turn. Returns the finished run row, or None when the bot had nothing new to read."""
    cur = await db.q1("select last_message_id from group_cursors where group_id = %s and bot_id = %s", gid, bot["bot_id"])
    new = await db.q("select gm.id, gm.author, gm.bot_id, gm.text, gm.kb_items, gm.sender_name, b.name, b.role "
                     "from group_messages gm left join bots b on b.id = gm.bot_id "
                     "where gm.group_id = %s and gm.id > %s order by gm.id",
                     gid, cur["last_message_id"] if cur else 0)
    if not new:
        return None
    lines = [(f"{m.get('sender_name') or 'User'} (pengguna): {m['text']}" if m["author"] == "user"
              else f"{m['name']} ({m['role']}): {m['text']}")
             for m in new if m["author"] != "system" and m["bot_id"] != bot["bot_id"]]
    lines += [f"Sistem: {m['text']}" for m in new if m["author"] == "system" and m["text"].startswith("Knowledge Base:")]
    await db.ex("insert into group_cursors (group_id, bot_id, last_message_id) values (%s, %s, %s) "
                "on conflict (group_id, bot_id) do update set last_message_id = excluded.last_message_id",
                gid, bot["bot_id"], new[-1]["id"])
    if not lines:
        return None
    tz = ZoneInfo((await settings.get(st.user_id))["timezone"])
    today = datetime.now(tz).date().isoformat()
    st.turn_bot = bot["bot_id"]
    if mention_only:
        # A bot that was asked by name may show "berpikir" straight away. In a group of AI employees only,
        # nothing is shown until a bot really writes (engine publishes the first words, run id included):
        # a bot that ends up staying silent never leaves a typing bubble behind.
        _typing(st.user_id, gid, bot["bot_id"], True, phase="thinking")
    ins = _instructions(g["name"], mems, today, mention_only)
    user_text = "\n".join(m["text"] for m in new if m["author"] == "user")
    block = await kb.retrieve(st.user_id, user_text, [str(i) for m in new for i in m["kb_items"] or []], [],
                              bot_id=bot["bot_id"])
    if block:
        ins += "\n\n" + block
    try:
        run = await engine.start_run(st.user_id, bot["bot_id"], f"grup-{gid}-{bot['bot_id']}", "\n".join(lines),
                                     "group", gid, ins)
        st.run_id, st.bot = str(run["id"]), bot["bot_id"]
        if mention_only:  # the client follows the run's own stream (text, steps): the bubble gets the run it watches
            _typing(st.user_id, gid, bot["bot_id"], True, phase="thinking", run_id=st.run_id)
        return await engine.wait_done(st.run_id)
    except BaseException:
        _turn_over(gid, st, bot["bot_id"])
        raise
    finally:
        st.run_id = st.bot = None


def _turn_over(gid: str, st: SendState, bot_id: str) -> None:
    """The bot's turn leaves the screen. Called after its message is posted, so the live bubble hands over to it."""
    st.turn_bot = None
    _typing(st.user_id, gid, bot_id, False)


async def _run_loop(gid: str, st: SendState, msgs: list[tuple[int, str]]) -> None:
    sid = st.send_id
    await db.ex("insert into group_sends (id, group_id, message_id, status) values (%s, %s, %s, 'running')",
                sid, gid, msgs[-1][0])
    _group_event(st.user_id, gid, "running")
    final = "done"
    try:
        stop_msg = await _loop_body(gid, st, msgs)
        if st.stopped:
            final = "stopped"
            await post(gid, "system", "Diskusi dihentikan.", send_id=sid)
        elif stop_msg:
            await post(gid, "system", stop_msg, send_id=sid)
    except ApiError as e:
        await post(gid, "system", f"Diskusi berhenti: {e.message}", send_id=sid)
    except Exception:
        await post(gid, "system", "Diskusi berhenti: terjadi kesalahan di server.", send_id=sid)
    await db.ex("update group_sends set status = %s, finished_at = now() where id = %s", final, sid)
    _group_event(st.user_id, gid, final)
    queued = [] if final == "stopped" else await db.q(
        "select gs.id, gs.message_id, gm.text from group_sends gs join group_messages gm "
        "on gm.id = gs.message_id where gs.group_id = %s and gs.status = 'queued' order by gs.created_at", gid)
    if not queued:
        ACTIVE.pop(gid, None)  # popped only after the queue check, so a new send cannot start a second loop
    else:
        # all queued user messages are already in the transcript: one loop covers them
        await db.ex("update group_sends set status = 'done', finished_at = now() where id = any(%s)",
                    [q["id"] for q in queued])
        _start_loop(st.user_id, gid, [(q["message_id"], q["text"]) for q in queued])


async def _loop_body(gid: str, st: SendState, msgs: list[tuple[int, str]]) -> str | None:
    """Rounds of bot turns. Returns the system message to post when a cap stopped the discussion."""
    g = await db.q1("select * from groups where id = %s", gid)
    mems = await members(gid)
    # A room with colleagues (any human member): only a bot the message names answers, whoever posted.
    mention_only = _mention_only(await human_members(gid))
    budget = (await engine.get_plan(st.user_id))["group_send_token_budget"]  # None = no limit
    by_id = {m["bot_id"]: m for m in mems}
    ment = set().union(*(_mentioned(t, mems) for _, t in msgs))
    responders = [m for m in mems if m["bot_id"] in ment] or ([] if mention_only else list(mems))
    posted = tokens = 0
    for rnd in range(1, MAX_ROUNDS + 1):
        round_msgs: list[tuple[str, str]] = []  # (bot_id, text) in order
        for bot in responders:
            if st.stopped or st.cancel_round:
                return None
            if posted >= MAX_BOT_MESSAGES:
                return f"Diskusi berhenti: batas {MAX_BOT_MESSAGES} pesan bot tercapai."
            row = await _turn(gid, st, bot, g, mems, mention_only)
            if row is None:
                continue
            try:
                tokens += row["total_tokens"]
                await db.ex("update group_sends set tokens_used = %s where id = %s", tokens, st.send_id)
                if row["status"] == "cancelled" or st.stopped:
                    return None
                if row["status"] != "completed":
                    return f"Diskusi berhenti: {bot['name']} gagal menjawab."
                text = (row["output"] or "").strip()
                if text.replace(SILENT, "").strip():
                    text = text.replace(SILENT, "").strip()
                    await post(gid, "bot", text, bot["bot_id"], row["id"], st.send_id)
                    posted += 1
                    round_msgs.append((bot["bot_id"], text))
                if budget is not None and tokens >= budget:
                    return f"Diskusi berhenti: batas {budget} token per kiriman tercapai."
            finally:
                _turn_over(gid, st, bot["bot_id"])
        # next round: members mentioned in this round who have not spoken after the mention
        nxt: set[str] = set()
        for i, (author, text) in enumerate(round_msgs):
            spoke_later = {b for b, _ in round_msgs[i + 1:]}
            nxt |= {b for b in _mentioned(text, mems) if b != author and b not in spoke_later}
        responders = [by_id[b] for b in by_id if b in nxt]
        if not responders:
            return None
        if rnd == MAX_ROUNDS:
            return f"Diskusi berhenti: batas {MAX_ROUNDS} ronde tercapai."
    return None


# ---------- startup ----------

async def recover() -> None:
    rows = await db.q("update group_sends set status = 'stopped', finished_at = now() "
                      "where status in ('queued', 'running') returning group_id, status")
    for gid in {str(r["group_id"]) for r in rows}:
        await post(gid, "system", "Diskusi terhenti karena server dimulai ulang.")
