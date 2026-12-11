"""External Group Sync: two-way bridge between a Pegawai AI Web Group and an external Telegram group.

Telegram Bot API never delivers messages sent by one bot to another bot in a group chat.
Therefore Pegawai AI's BFF (`groups.py`) remains the single coordinator:
  1. An admin starts pairing in Web/API -> gets a 6-char one-time code (`external_group_pairings`).
  2. In the Telegram group, a human sends `/link <CODE>` -> binds `(external_chat_id, thread_id)`
     to `group_id` (`external_group_links`).
  3. Inbound messages from humans in that Telegram group are appended to `group_messages` and run
     through `groups.send(...)` (respecting `@mention` and `mention_only` rules).
  4. Outbound messages posted in the Web Group (bot replies & web human messages) are mirrored to
     linked Telegram groups, using each bot's own Telegram token from `bot_channels` when available
     (falling back to the default `TELEGRAM_BOT_TOKEN` with a bold sender header), with anti-loop
     suppression for messages originating from the same Telegram chat/topic.
"""
import logging
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from . import artifacts, connections, db, plan_schema
from .errors import ApiError

log = logging.getLogger("bff.group_sync")

PAIRING_TTL = timedelta(minutes=10)
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_CODE_LEN = 6
_GROUP_CHAT_TYPES = {"group", "supergroup"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _new_code() -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(_CODE_LEN))


def _norm_thread(thread_id: Optional[int]) -> Optional[int]:
    if thread_id is None:
        return None
    try:
        val = int(thread_id)
        return val if val > 0 else None
    except (TypeError, ValueError):
        return None


def _sender_display_name(sender: dict[str, Any]) -> str:
    first = (sender.get("first_name") or "").strip()
    last = (sender.get("last_name") or "").strip()
    full = " ".join(p for p in (first, last) if p).strip()
    if full:
        return full
    username = (sender.get("username") or "").strip().lstrip("@")
    if username:
        return f"@{username}"
    return "Anggota Telegram"


def _parse_group_command(text: str) -> tuple[str, str]:
    """Parse `/cmd[@bot_username] [args]` into `(cmd_lower, args)`."""
    parts = text.strip().split(None, 1)
    if not parts or not parts[0].startswith("/"):
        return "", ""
    cmd = parts[0].split("@", 1)[0].lower()
    args = parts[1].strip() if len(parts) > 1 else ""
    return cmd, args


# ---------- API management (pairing / list / unlink) ----------


async def start_telegram_pairing(user_id: str, gid: str) -> dict[str, Any]:
    """Generate a one-time 6-char pairing code to connect a Telegram group to this Web Group."""
    from . import groups  # lazy to avoid circular import

    g = groups.ensure_active(await groups.get_group(user_id, gid))
    await db.ex("delete from external_group_pairings where expires_at <= now()")

    code = _new_code()
    for _ in range(5):
        exists = await db.q1("select 1 from external_group_pairings where code = %s", code)
        if not exists:
            break
        code = _new_code()

    expires_at = _now() + PAIRING_TTL
    await db.ex(
        "insert into external_group_pairings (code, group_id, user_id, channel, expires_at) "
        "values (%s, %s, %s, 'telegram', %s)",
        code,
        gid,
        user_id,
        expires_at,
    )
    return {
        "code": code,
        "command": f"/link {code}",
        "group_id": gid,
        "group_name": g["name"],
        "channel": "telegram",
        "expires_at": expires_at.isoformat(),
        "instructions": (
            f"Tambahkan bot Telegram Pegawai AI ke grup Telegram Anda "
            f"(pastikan Group Privacy di @BotFather sudah dimatikan), lalu kirim: /link {code}"
        ),
    }


async def list_links(
    user_id: str,
    gid: str,
    viewer_id: Optional[str] = None,
    admin: bool = True,
) -> list[dict[str, Any]]:
    """List external channels linked to this Web Group."""
    from . import groups

    await groups.get_group(user_id, gid, viewer_id, admin)
    rows = await db.q(
        "select id, group_id::text as group_id, channel, external_chat_id, thread_id, title, created_at "
        "from external_group_links where group_id = %s order by created_at",
        gid,
    )
    return [dict(r) for r in rows]


async def unlink(user_id: str, gid: str, link_id: str) -> None:
    """Disconnect one external group link from this Web Group."""
    from . import groups

    await groups.get_group(user_id, gid)
    gone = await db.q1(
        "delete from external_group_links where id = %s and group_id = %s returning id",
        link_id,
        gid,
    )
    if not gone:
        raise ApiError(404, "Tautan grup eksternal tidak ditemukan")


# ---------- Telegram pairing & lookup ----------


async def claim_telegram_pairing(
    code: str,
    chat_id: int,
    *,
    title: Optional[str] = None,
    thread_id: Optional[int] = None,
) -> dict[str, Any]:
    """Validate and consume a one-time pairing code, binding the Telegram group/topic to the Web Group."""
    norm_code = re.sub(r"\s+", "", (code or "").strip().upper())
    if not norm_code:
        raise ApiError(400, "Format: /link <KODE>. Dapatkan kode dari dasbor Pegawai AI.")

    pairing = await db.q1(
        "select code, group_id::text as group_id, user_id, expires_at "
        "from external_group_pairings "
        "where code = %s and channel = 'telegram' and expires_at > now()",
        norm_code,
    )
    if not pairing:
        raise ApiError(404, "Kode pairing tidak valid atau sudah kedaluwarsa. Buat kode baru dari dasbor Pegawai AI.")

    group = await db.q1(
        "select id::text as id, user_id, name, deleted_at, archived_at from groups where id = %s",
        pairing["group_id"],
    )
    if not group or group.get("deleted_at") or group.get("archived_at"):
        raise ApiError(404, "Grup tujuan tidak ditemukan atau sedang diarsipkan.")

    tid = _norm_thread(thread_id)
    clean_title = (title or "").strip()[:120] or f"Telegram Group {chat_id}"
    link_id = f"egl_{uuid.uuid4().hex[:16]}"

    existing = await db.q1(
        "select id from external_group_links "
        "where channel = 'telegram' and external_chat_id = %s and coalesce(thread_id, 0) = %s",
        chat_id,
        tid or 0,
    )
    if existing:
        link_id = existing["id"]
        await db.ex(
            "update external_group_links set group_id = %s, user_id = %s, title = %s, thread_id = %s "
            "where id = %s",
            group["id"],
            group["user_id"],
            clean_title,
            tid,
            link_id,
        )
    else:
        await db.ex(
            "insert into external_group_links (id, group_id, user_id, channel, external_chat_id, thread_id, title) "
            "values (%s, %s, %s, 'telegram', %s, %s, %s)",
            link_id,
            group["id"],
            group["user_id"],
            chat_id,
            tid,
            clean_title,
        )

    await db.ex("delete from external_group_pairings where code = %s", norm_code)
    return {
        "id": link_id,
        "group_id": group["id"],
        "group_name": group["name"],
        "user_id": group["user_id"],
        "external_chat_id": chat_id,
        "thread_id": tid,
        "title": clean_title,
    }


async def unlink_by_chat(chat_id: int, thread_id: Optional[int] = None) -> Optional[dict[str, Any]]:
    tid = _norm_thread(thread_id)
    row = await db.q1(
        "delete from external_group_links "
        "where channel = 'telegram' and external_chat_id = %s and coalesce(thread_id, 0) = %s "
        "returning id, group_id::text as group_id, title",
        chat_id,
        tid or 0,
    )
    return dict(row) if row else None


async def find_telegram_link(chat_id: int, thread_id: Optional[int] = None) -> Optional[dict[str, Any]]:
    """Find the active Web Group linked to a Telegram group (or Forum Topic)."""
    tid = _norm_thread(thread_id)
    row = await db.q1(
        "select l.id, l.group_id::text as group_id, l.user_id, l.external_chat_id, l.thread_id, l.title, "
        "g.name as group_name "
        "from external_group_links l "
        "join groups g on g.id = l.group_id "
        "where l.channel = 'telegram' and l.external_chat_id = %s and coalesce(l.thread_id, 0) = %s "
        "and g.deleted_at is null and g.archived_at is null",
        chat_id,
        tid or 0,
    )
    return dict(row) if row else None


async def _rewrite_telegram_bot_mentions(gid: str, text: str) -> str:
    """Rewrite `@bot_telegram_username` mentions (e.g. `@bimo_try_bot`) into `@BotName` so `groups._mentioned` matches."""
    if "@" not in text:
        return text
    from . import groups

    try:
        mems = await groups.members(gid)
        if not mems:
            return text
        by_id = {m["bot_id"]: (m.get("name") or m["bot_id"]).strip() for m in mems}
        rows = await db.q(
            "select bot_id, username from bot_channels "
            "where bot_id = any(%s) and platform = 'telegram' and username is not null",
            list(by_id.keys()),
        )
    except Exception:
        return text

    rewritten = text
    for row in rows:
        uname = (row.get("username") or "").strip().lstrip("@")
        target = by_id.get(row.get("bot_id"))
        if uname and target:
            rewritten = re.sub(rf"@{re.escape(uname)}\b", f"@{target}", rewritten, flags=re.IGNORECASE)
    return rewritten


def _clean_outbound_text(text: str) -> str:
    """Strip internal `<MEDIA:...>` tags and replace raw plan JSON fences with a readable Telegram note."""
    cleaned = artifacts.strip_media_tags(text or "").strip()
    plan, _ = plan_schema.parse(cleaned)
    if plan:
        body = plan_schema.strip(cleaned)
        title = plan.get("title") or "Rencana konten"
        days = len(plan.get("days") or [])
        note = f"Rencana **{title}** ({days} hari) menunggu persetujuan di dasbor Pegawai AI."
        cleaned = f"{body}\n\n{note}" if body else note
    return cleaned


def _send_result_ok(res: Any) -> bool:
    if not isinstance(res, dict) or not res.get("ok"):
        return False
    chunks = res.get("chunks")
    if isinstance(chunks, list) and chunks:
        return all(isinstance(c, dict) and bool(c.get("ok")) for c in chunks)
    return True


# ---------- Inbound Telegram group handler ----------


async def handle_telegram_group_message(message: dict[str, Any]) -> dict[str, Any]:
    """Process one incoming message from a Telegram `group` or `supergroup`."""
    from . import groups, telegram

    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    chat_type = (chat.get("type") or "").lower()
    if not chat_id or chat_type not in _GROUP_CHAT_TYPES:
        return {"ok": True, "status": "not_a_group"}

    sender = message.get("from") or {}
    if sender.get("is_bot"):
        return {"ok": True, "status": "bot_message_ignored", "chat_id": chat_id}

    thread_id = _norm_thread(message.get("message_thread_id"))
    text = (message.get("text") or message.get("caption") or "").strip()
    if not text:
        return {"ok": True, "status": "empty_group_message", "chat_id": chat_id}

    cmd, args = _parse_group_command(text)
    if cmd == "/link":
        try:
            linked = await claim_telegram_pairing(
                args,
                int(chat_id),
                title=chat.get("title"),
                thread_id=thread_id,
            )
            mems = await groups.members(linked["group_id"])
            roster = ", ".join(f"@{m['name']}" for m in mems) or "-"
            reply = (
                f"Grup Telegram ini berhasil terhubung ke grup Web **{linked['group_name']}**.\n"
                f"Pegawai AI di grup ini: {roster}\n"
                "Kirim pesan di sini untuk mulai berdiskusi (atau ketik `/unlink` untuk memutus tautan)."
            )
            await telegram.send_telegram_message(int(chat_id), reply, message_thread_id=thread_id)
            return {
                "ok": True,
                "status": "group_linked",
                "chat_id": chat_id,
                "group_id": linked["group_id"],
                "link_id": linked["id"],
            }
        except ApiError as e:
            await telegram.send_telegram_message(int(chat_id), e.message, message_thread_id=thread_id)
            return {"ok": True, "status": "group_link_failed", "chat_id": chat_id, "error": e.message}

    if cmd == "/unlink":
        removed = await unlink_by_chat(int(chat_id), thread_id=thread_id)
        if removed:
            reply = "Tautan grup Telegram ini ke Pegawai AI telah diputus."
            status = "group_unlinked"
        else:
            reply = "Grup Telegram ini belum terhubung ke grup Pegawai AI mana pun."
            status = "group_not_linked"
        await telegram.send_telegram_message(int(chat_id), reply, message_thread_id=thread_id)
        return {"ok": True, "status": status, "chat_id": chat_id}

    if cmd == "/groupstatus":
        link = await find_telegram_link(int(chat_id), thread_id=thread_id)
        if not link:
            reply = "Grup Telegram ini belum terhubung ke grup Web Pegawai AI. Gunakan `/link <KODE>`."
        else:
            mems = await groups.members(link["group_id"])
            roster = ", ".join(f"@{m['name']}" for m in mems) or "-"
            reply = (
                f"Terhubung ke grup Web **{link['group_name']}**.\n"
                f"Pegawai AI: {roster}"
            )
        await telegram.send_telegram_message(int(chat_id), reply, message_thread_id=thread_id)
        return {"ok": True, "status": "group_status", "chat_id": chat_id, "linked": bool(link)}

    link = await find_telegram_link(int(chat_id), thread_id=thread_id)
    if not link:
        return {"ok": True, "status": "unlinked_group_ignored", "chat_id": chat_id}

    sender_name = _sender_display_name(sender)
    tg_uid = sender.get("id")
    sender_payload = {
        "id": f"tg:{tg_uid}" if tg_uid is not None else "tg:unknown",
        "name": sender_name,
    }
    normalized_text = await _rewrite_telegram_bot_mentions(link["group_id"], text)
    try:
        res = await groups.send(
            link["user_id"],
            link["group_id"],
            normalized_text,
            "queue",
            sender=sender_payload,
            source_channel="telegram",
            source_chat_id=int(chat_id),
            source_thread_id=thread_id,
        )
        return {
            "ok": True,
            "status": "group_message_routed",
            "chat_id": chat_id,
            "group_id": link["group_id"],
            "message_id": res["message"]["id"],
            "queued": bool(res.get("queued")),
            "waiting_for_mention": bool(res.get("waiting_for_mention")),
        }
    except ApiError as e:
        log.warning("Linked Telegram group %s send failed: %s", chat_id, e.message)
        if e.status in (402, 409):
            await telegram.send_telegram_message(int(chat_id), e.message, message_thread_id=thread_id)
        return {"ok": True, "status": "group_send_error", "chat_id": chat_id, "error": e.message}


# ---------- Outbound fan-out (Web Group -> Telegram Group) ----------


async def _resolve_bot_telegram(bot_id: str) -> tuple[Optional[str], str]:
    """Return `(per_bot_token_or_None, bot_display_name)` for outbound fan-out."""
    bot_row = await db.q1("select name from bots where id = %s", bot_id)
    bot_name = (bot_row or {}).get("name") or bot_id
    ch = await db.q1(
        "select token_enc from bot_channels "
        "where bot_id = %s and platform = 'telegram' and status = 'connected' and token_enc is not null",
        bot_id,
    )
    if ch and ch.get("token_enc"):
        try:
            tok = connections.decrypt(ch["token_enc"])
            if tok:
                return tok, bot_name
        except Exception:
            log.debug("Could not decrypt bot_channels token for %s; falling back to default token", bot_id)
    return None, bot_name


async def mirror_to_external(
    gid: str,
    author: str,
    text: str,
    *,
    bot_id: Optional[str] = None,
    sender: Optional[dict[str, Any]] = None,
    source_channel: Optional[str] = None,
    source_chat_id: Optional[int] = None,
    source_thread_id: Optional[int] = None,
) -> int:
    """Mirror a posted Web Group message out to all linked external Telegram groups.

    Best-effort: never raises so it cannot break `groups.post`. Returns the count of targets sent.
    """
    if author not in ("bot", "user") or not (text or "").strip():
        return 0

    try:
        links = await db.q(
            "select id, channel, external_chat_id, thread_id from external_group_links "
            "where group_id = %s and channel = 'telegram'",
            gid,
        )
    except Exception as e:
        log.debug("Skip external group mirror for %s: %s", gid, type(e).__name__)
        return 0

    if not links:
        return 0

    from . import telegram

    src_tid = _norm_thread(source_thread_id) or 0
    clean_text = _clean_outbound_text(text)
    if not clean_text:
        return 0

    token: Optional[str] = None
    bot_name = bot_id or "Pegawai AI"
    outbound_text = clean_text
    fallback_text = clean_text

    if author == "bot" and bot_id:
        try:
            token, bot_name = await _resolve_bot_telegram(bot_id)
        except Exception:
            token, bot_name = None, bot_id
        fallback_text = f"**{bot_name}**\n{clean_text}"
        outbound_text = clean_text if token else fallback_text
    elif author == "user":
        sender_name = ((sender or {}).get("name") or "Tim").strip()
        outbound_text = f"**[{sender_name}]**\n{clean_text}"
        fallback_text = outbound_text

    sent_count = 0
    for link in links:
        chat_id = int(link["external_chat_id"])
        tid = _norm_thread(link.get("thread_id"))
        if (
            source_channel == "telegram"
            and source_chat_id is not None
            and chat_id == int(source_chat_id)
            and (tid or 0) == src_tid
        ):
            continue
        try:
            res = await telegram.send_telegram_message(
                chat_id,
                outbound_text,
                token=token,
                message_thread_id=tid,
            )
            if token and not _send_result_ok(res):
                log.warning(
                    "Per-bot Telegram send failed for bot=%s chat=%s; falling back to coordinator bot",
                    bot_id,
                    chat_id,
                )
                res = await telegram.send_telegram_message(
                    chat_id,
                    fallback_text,
                    token=None,
                    message_thread_id=tid,
                )
            if _send_result_ok(res):
                sent_count += 1
            else:
                log.warning("Telegram mirror returned not-ok for group %s chat %s", gid, chat_id)
        except Exception as e:
            log.warning("Failed mirroring group %s to Telegram chat %s: %s", gid, chat_id, type(e).__name__)
    return sent_count
