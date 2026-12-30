"""K3 Pelanggan / Human Handover: WhatsApp conversation queue, messages, takeover, and return-to-bot."""
import asyncio
import hashlib
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from . import cache, db
from .errors import ApiError

log = logging.getLogger("bff.handover")

TAKEOVER_DURATION_S = 7200
_VALID_STATES = ("bot", "needs_human", "human")
_ORIG_DB_Q = db.q
_BACKFILLED_CACHE = cache.TTLCache(max_entries=256, default_ttl=300.0)
_EXPIRE_CHECK_CACHE = cache.TTLCache(max_entries=256, default_ttl=30.0)


def conv_id(user_id: str, sender: str) -> str:
    digest = hashlib.sha256(f"{user_id}:{sender}".encode("utf-8")).hexdigest()[:16]
    return f"wa_{digest}"


def _phone_tail(sender: str) -> str:
    digits = "".join(ch for ch in (sender or "") if ch.isdigit())
    return digits[-4:] if len(digits) >= 4 else (sender or "")[-4:]


def _infer_reason(intent: str, status: str) -> str:
    u = (intent or "").upper()
    if u in ("HUMAN_TAKEOVER", "HUMAN_TAKEOVER_ACTIVE"):
        return "asked_human"
    if "REFUND" in u or "RETURN" in u:
        return "refund"
    if "COMPLAINT" in u or "ESCALAT" in u or status == "escalated":
        return "complaint"
    return "other" if status == "needs_human" else ""


def _publish_handover(user_id: str, conv: dict[str, Any]) -> None:
    """SSE `handover` frame for the owner only: the payload names the customer, so it never goes on
    the shared `*` stream that every tenant's browser subscribes to."""
    try:
        from .engine import hub
        hub.publish(f"user:{user_id}", "handover", {
            "conversation_id": str(conv.get("id") or ""),
            "state": str(conv.get("state") or "bot"),
            "reason": str(conv.get("reason") or ""),
            "customer": str(conv.get("customer") or "Pelanggan"),
            "bot_id": str(conv.get("bot_id") or ""),
            "at": datetime.now(timezone.utc).isoformat(),
        })
    except Exception:
        pass


def _conv_view(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(r["id"]),
        "channel": "whatsapp",
        "customer": str(r.get("customer") or ""),
        "phone_tail": _phone_tail(str(r.get("sender") or "")),
        "bot_id": str(r.get("bot_id") or "siti"),
        "state": str(r.get("state") or "bot") if r.get("state") in _VALID_STATES else "bot",
        "reason": str(r.get("reason") or ""),
        "taken_by": str(r.get("taken_by") or ""),
        "resume_at": r.get("resume_at"),
        "last_message": str(r.get("last_message") or ""),
        "last_at": r.get("last_at") or r.get("updated_at") or r.get("since"),
        "message_count": int(r.get("message_count") or 0),
        "since": r.get("since") or r.get("updated_at"),
    }


async def sync_from_message(
    user_id: str,
    sender: str,
    customer_name: str,
    bot_id: str,
    *,
    status: str,
    intent: str,
) -> None:
    cid = conv_id(user_id, sender)
    cust = (customer_name or "").strip()
    existing = await db.q1(
        "SELECT id, state FROM whatsapp_handovers WHERE user_id = %s AND sender = %s",
        user_id, sender,
    )
    if intent == "BOT_RESUME":
        new_state, reason, taken_by, resume_at = "bot", "", "", None
    elif status == "needs_human":
        if existing and existing.get("state") == "human":
            # Keep active staff takeover while refreshing customer/updated_at
            await db.ex(
                "UPDATE whatsapp_handovers SET customer = COALESCE(NULLIF(%s, ''), customer), updated_at = now() WHERE id = %s",
                cust, cid,
            )
            row = await db.q1("SELECT * FROM whatsapp_handovers WHERE id = %s AND user_id = %s", cid, user_id)
            _publish_handover(user_id, _conv_view(row or {**existing, "customer": cust, "state": "human"}))
            return
        new_state = "needs_human"
        reason = _infer_reason(intent, status)
        taken_by = ""
        resume_at = datetime.now(timezone.utc) + timedelta(seconds=TAKEOVER_DURATION_S)
    elif existing:
        await db.ex(
            "UPDATE whatsapp_handovers SET customer = COALESCE(NULLIF(%s, ''), customer), "
            "bot_id = CASE WHEN %s <> 'human' THEN %s ELSE bot_id END, updated_at = now() WHERE id = %s",
            cust, bot_id, bot_id, cid,
        )
        return
    else:
        new_state, reason, taken_by, resume_at = "bot", "", "", None

    await db.ex(
        """
        INSERT INTO whatsapp_handovers (id, user_id, sender, customer, bot_id, state, reason, taken_by, resume_at, since, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, now(), now())
        ON CONFLICT (user_id, sender) DO UPDATE SET
            customer = COALESCE(NULLIF(excluded.customer, ''), whatsapp_handovers.customer),
            bot_id = CASE WHEN excluded.bot_id <> 'human' THEN excluded.bot_id ELSE whatsapp_handovers.bot_id END,
            state = excluded.state,
            reason = excluded.reason,
            taken_by = excluded.taken_by,
            resume_at = excluded.resume_at,
            since = CASE WHEN whatsapp_handovers.state <> excluded.state THEN now() ELSE whatsapp_handovers.since END,
            updated_at = now()
        """,
        cid, user_id, sender, cust, bot_id if bot_id != "human" else "siti",
        new_state, reason, taken_by, resume_at,
    )
    row = await db.q1("SELECT * FROM whatsapp_handovers WHERE id = %s AND user_id = %s", cid, user_id)
    _publish_handover(user_id, _conv_view(row or {"id": cid, "state": new_state, "reason": reason, "customer": cust, "bot_id": bot_id}))


async def _ensure_backfilled(user_id: str) -> None:
    """Create default handover rows for any historical whatsapp_messages senders missing from whatsapp_handovers."""
    if db.q is _ORIG_DB_Q and _BACKFILLED_CACHE.has(user_id):
        return
    missing = await db.q(
        """
        SELECT DISTINCT ON (m.sender)
            m.sender, m.customer_name, m.bot_id, m.status, m.created_at
        FROM whatsapp_messages m
        LEFT JOIN whatsapp_handovers h ON h.user_id = m.user_id AND h.sender = m.sender
        WHERE m.user_id = %s AND h.id IS NULL
        ORDER BY m.sender, m.created_at DESC
        """,
        user_id,
    )
    for r in missing:
        cid = conv_id(user_id, r["sender"])
        st = "needs_human" if r.get("status") == "needs_human" else "bot"
        rsn = "asked_human" if st == "needs_human" else ""
        bid = r.get("bot_id") or "siti"
        if bid == "human":
            bid = "siti"
        await db.ex(
            """
            INSERT INTO whatsapp_handovers (id, user_id, sender, customer, bot_id, state, reason, since, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (user_id, sender) DO NOTHING
            """,
            cid, user_id, r["sender"], str(r.get("customer_name") or ""), bid, st, rsn, r["created_at"], r["created_at"],
        )
    if db.q is _ORIG_DB_Q:
        _BACKFILLED_CACHE.set(user_id, True)


async def _expire_due(user_id: str) -> None:
    """A staff takeover ends by itself at `resume_at`: put those conversations back to the bot and announce it.
    The queue is read at least once a minute by an open app, so the state change and its event arrive without a click."""
    if db.q is _ORIG_DB_Q and _EXPIRE_CHECK_CACHE.has(user_id):
        return
    rows = await db.q(
        "UPDATE whatsapp_handovers SET state = 'bot', reason = '', taken_by = '', resume_at = NULL, since = now(), updated_at = now() "
        "WHERE user_id = %s AND state = 'human' AND resume_at IS NOT NULL AND resume_at <= now() RETURNING *",
        user_id,
    )
    if db.q is _ORIG_DB_Q:
        _EXPIRE_CHECK_CACHE.set(user_id, True)
    for r in rows or []:
        _publish_handover(user_id, _conv_view(r))


_LATERAL_LAST_MSG = """
        LEFT JOIN LATERAL (
            SELECT (SELECT COUNT(*)::int FROM whatsapp_messages m2 WHERE m2.user_id = h.user_id AND m2.sender = h.sender) AS cnt,
                   m.message AS last_msg,
                   m.created_at AS last_at
            FROM whatsapp_messages m
            WHERE m.user_id = h.user_id AND m.sender = h.sender
            ORDER BY m.created_at DESC
            LIMIT 1
        ) agg ON true
"""


async def _load_enriched(user_id: str) -> list[dict[str, Any]]:
    await _expire_due(user_id)
    await _ensure_backfilled(user_id)
    rows = await db.q(
        f"""
        SELECT h.*,
               COALESCE(agg.cnt, 0) AS message_count,
               COALESCE(agg.last_msg, '') AS last_message,
               COALESCE(agg.last_at, h.updated_at) AS last_at
        FROM whatsapp_handovers h
        {_LATERAL_LAST_MSG}
        WHERE h.user_id = %s
        ORDER BY COALESCE(agg.last_at, h.updated_at) DESC, h.id DESC
        """,
        user_id,
    )
    return [_conv_view(r) for r in rows]


async def list_conversations(
    user_id: str,
    *,
    state: Optional[str] = None,
    bot_id: Optional[str] = None,
    before: Optional[str] = None,
    limit: int = 30,
) -> dict[str, Any]:
    cap = max(1, min(int(limit), 100))
    if db.q is _ORIG_DB_Q and not before:
        await _expire_due(user_id)
        await _ensure_backfilled(user_id)
        where_parts = ["h.user_id = %s"]
        params: list[Any] = [user_id]
        if state == "open":
            where_parts.append("h.state IN ('needs_human', 'human')")
        elif state in _VALID_STATES:
            where_parts.append("h.state = %s")
            params.append(state)
        if bot_id:
            where_parts.append("h.bot_id = %s")
            params.append(bot_id)
        where_sql = " AND ".join(where_parts)
        rows, count_rows = await asyncio.gather(
            db.q(
                f"""
                SELECT h.*,
                       COALESCE(agg.cnt, 0) AS message_count,
                       COALESCE(agg.last_msg, '') AS last_message,
                       COALESCE(agg.last_at, h.updated_at) AS last_at
                FROM whatsapp_handovers h
                {_LATERAL_LAST_MSG}
                WHERE {where_sql}
                ORDER BY COALESCE(agg.last_at, h.updated_at) DESC, h.id DESC
                LIMIT %s
                """,
                *params, cap + 1,
            ),
            db.q("SELECT state, COUNT(*)::int AS n FROM whatsapp_handovers WHERE user_id = %s GROUP BY state", user_id),
        )
        counts = {"needs_human": 0, "human": 0, "bot": 0}
        for cr in count_rows:
            st = cr.get("state")
            if st in counts:
                counts[st] = int(cr.get("n") or 0)
        page = [_conv_view(r) for r in rows[:cap]]
        nxt = page[-1]["id"] if len(rows) > cap and page else None
        return {"items": page, "next": nxt, "counts": counts}

    all_items = await _load_enriched(user_id)
    counts = {"needs_human": 0, "human": 0, "bot": 0}
    for it in all_items:
        if it["state"] in counts:
            counts[it["state"]] += 1

    filtered = all_items
    if state == "open":
        filtered = [x for x in filtered if x["state"] in ("needs_human", "human")]
    elif state in _VALID_STATES:
        filtered = [x for x in filtered if x["state"] == state]
    if bot_id:
        filtered = [x for x in filtered if x["bot_id"] == bot_id]
    if before:
        idx = next((i for i, x in enumerate(filtered) if x["id"] == before), None)
        if idx is not None:
            filtered = filtered[idx + 1:]

    page = filtered[:cap]
    nxt = page[-1]["id"] if len(filtered) > cap and page else None
    return {"items": page, "next": nxt, "counts": counts}


async def get_conversation(user_id: str, cid: str) -> dict[str, Any]:
    rows = await db.q(
        f"""
        SELECT h.*,
               COALESCE(agg.cnt, 0) AS message_count,
               COALESCE(agg.last_msg, '') AS last_message,
               COALESCE(agg.last_at, h.updated_at) AS last_at
        FROM whatsapp_handovers h
        {_LATERAL_LAST_MSG}
        WHERE h.user_id = %s AND h.id = %s
        """,
        user_id, cid,
    )
    for r in rows:
        if r.get("id") == cid:
            return _conv_view(r)
    raise ApiError(404, "Percakapan tidak ditemukan.")


async def list_messages(
    user_id: str,
    cid: str,
    *,
    before: Optional[str] = None,
    limit: int = 50,
) -> dict[str, Any]:
    row = await db.q1("SELECT * FROM whatsapp_handovers WHERE id = %s AND user_id = %s", cid, user_id)
    if not row:
        raise ApiError(404, "Percakapan tidak ditemukan.")

    cap = max(1, min(int(limit), 100))
    if db.q is _ORIG_DB_Q and not before:
        msg_rows = await db.q(
            """
            SELECT * FROM (
                SELECT id, direction, message, response_text, bot_id, created_at
                FROM whatsapp_messages
                WHERE user_id = %s AND sender = %s
                ORDER BY created_at DESC, id DESC
                LIMIT %s
            ) sub
            ORDER BY created_at ASC, id ASC
            """,
            user_id, row["sender"], cap + 1,
        )
    else:
        msg_rows = await db.q(
            """
            SELECT id, direction, message, response_text, bot_id, created_at
            FROM whatsapp_messages
            WHERE user_id = %s AND sender = %s
            ORDER BY created_at ASC, id ASC
            """,
            user_id, row["sender"],
        )
    items: list[dict[str, Any]] = []
    for m in msg_rows:
        mid = str(m["id"])
        bid = str(m.get("bot_id") or row["bot_id"] or "siti")
        if m.get("direction") == "outbound":
            items.append({"id": mid, "from": "staff" if bid == "human" else "bot", "bot_id": bid, "text": str(m.get("message") or ""), "at": m["created_at"]})
        else:
            items.append({"id": mid, "from": "customer", "bot_id": bid, "text": str(m.get("message") or ""), "at": m["created_at"]})
            if m.get("response_text"):
                items.append({"id": f"{mid}:reply", "from": "bot", "bot_id": bid, "text": str(m["response_text"]), "at": m["created_at"]})

    if before:
        idx = next((i for i, x in enumerate(items) if x["id"] == before), None)
        if idx is not None:
            items = items[:idx]
    if len(items) > cap:
        nxt = items[-cap]["id"]
        items = items[-cap:]
    else:
        nxt = None
    return {"items": items, "next": nxt}


async def takeover(user_id: str, cid: str, *, staff_name: str = "Staf") -> dict[str, Any]:
    row = await db.q1("SELECT * FROM whatsapp_handovers WHERE id = %s AND user_id = %s", cid, user_id)
    if not row:
        raise ApiError(404, "Percakapan tidak ditemukan.")
    from . import whatsapp
    whatsapp.pause_sender(row["sender"], duration_seconds=TAKEOVER_DURATION_S)
    resume_at = datetime.now(timezone.utc) + timedelta(seconds=TAKEOVER_DURATION_S)
    await db.ex(
        """
        UPDATE whatsapp_handovers
        SET state = 'human', taken_by = %s, resume_at = %s, since = now(), updated_at = now()
        WHERE id = %s AND user_id = %s
        """,
        (staff_name or "Staf").strip(), resume_at, cid, user_id,
    )
    _EXPIRE_CHECK_CACHE.invalidate(user_id)
    conv = await get_conversation(user_id, cid)
    _publish_handover(user_id, conv)
    return conv


async def hand_back(user_id: str, cid: str) -> dict[str, Any]:
    row = await db.q1("SELECT * FROM whatsapp_handovers WHERE id = %s AND user_id = %s", cid, user_id)
    if not row:
        raise ApiError(404, "Percakapan tidak ditemukan.")
    from . import whatsapp
    whatsapp.resume_sender(row["sender"])
    await db.ex(
        """
        UPDATE whatsapp_handovers
        SET state = 'bot', reason = '', taken_by = '', resume_at = NULL, since = now(), updated_at = now()
        WHERE id = %s AND user_id = %s
        """,
        cid, user_id,
    )
    conv = await get_conversation(user_id, cid)
    _publish_handover(user_id, conv)
    return conv
