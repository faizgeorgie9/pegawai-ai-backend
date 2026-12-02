"""R2: Per-user Instagram Business/Creator publishing + analytics, and per-user Canva MCP proxy."""
import json
import logging
import re
import uuid
from typing import Any, Optional

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from . import actions, artifacts, config, connections, db
from .errors import ApiError

log = logging.getLogger("bff.social")

IG_GRAPH = "https://graph.instagram.com/v21.0"
FB_GRAPH = "https://graph.facebook.com/v21.0"


def _graph_base(meta: dict[str, Any]) -> str:
    return FB_GRAPH if meta.get("api_mode") == "facebook_graph" else IG_GRAPH
MAX_CAPTION = 2200
MAX_CAROUSEL = 10
HTTP_TIMEOUT = 25.0
_CANVA_EXPORT_URL_RE = re.compile(r"https://[^\s\"'<>]+\.(?:png|jpe?g|pdf|mp4)(?:\?[^\s\"'<>]*)?", re.I)


def _post_view(r: dict[str, Any]) -> dict[str, Any]:
    atts = r.get("attachment_ids") or []
    if isinstance(atts, str):
        try:
            atts = json.loads(atts)
        except ValueError:
            atts = []
    return {
        "id": str(r["id"]),
        "platform": str(r.get("platform") or "instagram"),
        "kind": str(r.get("kind") or "image"),
        "caption": str(r.get("caption") or ""),
        "attachment_ids": [str(x) for x in atts],
        "status": str(r.get("status") or "draft"),
        "remote_id": r.get("remote_id"),
        "permalink": r.get("permalink"),
        "error": r.get("error"),
        "created_at": r.get("created_at"),
        "published_at": r.get("published_at"),
    }


async def _require_instagram(user_id: str) -> tuple[str, dict[str, Any]]:
    tok = await connections.access_token(user_id, "instagram")
    meta = await connections.meta_of(user_id, "instagram")
    acct_type = str(meta.get("account_type") or "").upper()
    if acct_type == "PERSONAL":
        raise ApiError(
            422,
            "Akun Instagram ini masih akun pribadi. Ubah dulu ke akun Bisnis atau Kreator (gratis), lalu hubungkan lagi.",
            reason="personal",
        )
    ig_id = str(meta.get("ig_user_id") or "")
    if not ig_id:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
            me = await c.get(f"{IG_GRAPH}/me", params={"fields": "id,username,account_type", "access_token": tok})
            if me.status_code == 401:
                await connections.mark_reconnect(user_id, "instagram")
                raise ApiError(409, connections.RECONNECT_MSG.format(name="Instagram"), needs="reconnect")
            if me.status_code != 200:
                raise ApiError(502, "Gagal memeriksa akun Instagram.")
            mj = me.json()
            if str(mj.get("account_type") or "").upper() not in ("BUSINESS", "CREATOR"):
                raise ApiError(422, "Akun Instagram pribadi tidak didukung.", reason="personal")
            ig_id = str(mj.get("id") or "")
            meta = {"ig_user_id": ig_id, "username": str(mj.get("username") or ""), "account_type": str(mj.get("account_type") or "")}
    return tok, meta


async def draft_post(
    user_id: str,
    bot_id: str,
    *,
    platform: str = "instagram",
    caption: str = "",
    attachment_ids: Optional[list[str]] = None,
    kind: str = "image",
) -> dict[str, Any]:
    if platform != "instagram":
        raise ApiError(400, "Platform belum didukung.")
    if kind not in ("image", "carousel", "reel"):
        raise ApiError(400, "Jenis postingan harus image, carousel, atau reel.")
    cap = (caption or "").strip()
    if len(cap) > MAX_CAPTION:
        raise ApiError(422, f"Caption maksimal {MAX_CAPTION} karakter.")
    ids = [str(x).strip() for x in (attachment_ids or []) if str(x).strip()]
    if not ids:
        raise ApiError(400, "Minimal 1 lampiran gambar/video diperlukan.")
    if kind == "image" and len(ids) != 1:
        raise ApiError(400, "Postingan image membutuhkan tepat 1 gambar (gunakan carousel untuk lebih dari 1).")
    if kind == "carousel" and not (2 <= len(ids) <= MAX_CAROUSEL):
        raise ApiError(400, f"Carousel membutuhkan 2 sampai {MAX_CAROUSEL} media.")
    if kind == "reel" and len(ids) != 1:
        raise ApiError(400, "Reel membutuhkan tepat 1 video.")

    for aid in ids:
        row, _ = await artifacts.get_owned_artifact(aid, user_id)
        mime = str(row.get("mime") or "")
        if kind == "reel" and not mime.startswith("video/"):
            raise ApiError(422, "Reel harus berupa berkas video MP4.")
        if kind == "image" and not mime.startswith("image/"):
            raise ApiError(422, "Postingan gambar harus berupa berkas gambar.")

    pid = f"sp_{uuid.uuid4().hex[:18]}"
    row = await db.q1(
        """
        INSERT INTO social_posts (id, user_id, bot_id, platform, kind, caption, attachment_ids, status)
        VALUES (%s, %s, %s, 'instagram', %s, %s, %s::jsonb, 'draft')
        RETURNING *
        """,
        pid, user_id, bot_id, kind, cap, json.dumps(ids),
    )
    return _post_view(row)


async def request_publish_post(
    user_id: str,
    bot_id: str,
    draft_id: str,
    source: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    post = await db.q1("SELECT * FROM social_posts WHERE id = %s AND user_id = %s", draft_id, user_id)
    if not post:
        raise ApiError(404, "Draf postingan tidak ditemukan.")
    if post["status"] == "published":
        raise ApiError(409, "Postingan ini sudah diterbitkan.")

    _, meta = await _require_instagram(user_id)
    username = str(meta.get("username") or "").lstrip("@")
    atts = post.get("attachment_ids") or []
    if isinstance(atts, str):
        atts = json.loads(atts)

    await db.ex("UPDATE social_posts SET status = 'awaiting_approval' WHERE id = %s AND user_id = %s", draft_id, user_id)
    payload = {
        "platform": "instagram",
        "kind": post["kind"],
        "caption": post["caption"],
        "attachment_ids": [str(x) for x in atts],
        "draft_id": draft_id,
        "account": f"@{username}" if username else None,
    }
    summary = f"Posting ke Instagram @{username or 'Instagram'} ({post['kind']})"
    return await actions.ask(user_id, "social_publish_post", summary, payload, source)


async def publish_post_now(user_id: str, payload: dict[str, Any]) -> str:
    """Executor invoked by `actions.approve` when the user clicks Setujui."""
    draft_id = str(payload.get("draft_id") or "")
    post = await db.q1("SELECT * FROM social_posts WHERE id = %s AND user_id = %s", draft_id, user_id)
    if not post:
        raise ApiError(404, "Draf postingan tidak ditemukan.")

    await db.ex("UPDATE social_posts SET status = 'publishing', error = NULL WHERE id = %s AND user_id = %s", draft_id, user_id)
    try:
        tok, meta = await _require_instagram(user_id)
        ig_id = meta["ig_user_id"]
        graph_base = _graph_base(meta)
        atts = post.get("attachment_ids") or []
        if isinstance(atts, str):
            atts = json.loads(atts)
        urls: list[tuple[str, str]] = []
        for aid in atts:
            row, _ = await artifacts.get_owned_artifact(str(aid), user_id)
            minted = await artifacts.mint_public_token(str(aid), user_id, ttl_hours=24)
            urls.append((minted["url"], str(row.get("mime") or "")))

        async with httpx.AsyncClient(timeout=60.0) as c:
            if post["kind"] == "carousel":
                children: list[str] = []
                for media_url, mime in urls:
                    item_params = {"is_carousel_item": "true", "access_token": tok}
                    if mime.startswith("video/"):
                        item_params.update({"media_type": "VIDEO", "video_url": media_url})
                    else:
                        item_params["image_url"] = media_url
                    r_item = await c.post(f"{graph_base}/{ig_id}/media", params=item_params)
                    if r_item.status_code != 200 or not r_item.json().get("id"):
                        raise ApiError(502, "Instagram gagal menyiapkan salah satu media carousel.")
                    children.append(str(r_item.json()["id"]))
                r_cont = await c.post(
                    f"{graph_base}/{ig_id}/media",
                    params={"media_type": "CAROUSEL", "children": ",".join(children), "caption": post["caption"], "access_token": tok},
                )
            elif post["kind"] == "reel":
                r_cont = await c.post(
                    f"{graph_base}/{ig_id}/media",
                    params={"media_type": "REELS", "video_url": urls[0][0], "caption": post["caption"], "access_token": tok},
                )
            else:
                r_cont = await c.post(
                    f"{graph_base}/{ig_id}/media",
                    params={"image_url": urls[0][0], "caption": post["caption"], "access_token": tok},
                )

            if r_cont.status_code == 401:
                await connections.mark_reconnect(user_id, "instagram")
                raise ApiError(409, connections.RECONNECT_MSG.format(name="Instagram"), needs="reconnect")
            if r_cont.status_code != 200 or not r_cont.json().get("id"):
                raise ApiError(502, "Instagram menolak media yang dikirim.")
            creation_id = str(r_cont.json()["id"])

            r_pub = await c.post(
                f"{graph_base}/{ig_id}/media_publish",
                params={"creation_id": creation_id, "access_token": tok},
            )
            if r_pub.status_code != 200 or not r_pub.json().get("id"):
                raise ApiError(502, "Gagal menerbitkan postingan ke Instagram.")
            media_id = str(r_pub.json()["id"])

            permalink: Optional[str] = None
            r_perm = await c.get(f"{graph_base}/{media_id}", params={"fields": "permalink", "access_token": tok})
            if r_perm.status_code == 200:
                permalink = r_perm.json().get("permalink")

        await db.ex(
            "UPDATE social_posts SET status = 'published', remote_id = %s, permalink = %s, error = NULL, published_at = now() WHERE id = %s AND user_id = %s",
            media_id, permalink, draft_id, user_id,
        )
        return f"Sudah terbit di Instagram{': ' + permalink if permalink else '.'}"
    except ApiError as e:
        await db.ex("UPDATE social_posts SET status = 'failed', error = %s WHERE id = %s AND user_id = %s", e.message, draft_id, user_id)
        raise
    except httpx.HTTPError:
        msg = "Gagal menghubungi Instagram saat menerbitkan."
        await db.ex("UPDATE social_posts SET status = 'failed', error = %s WHERE id = %s AND user_id = %s", msg, draft_id, user_id)
        raise ApiError(502, msg)


async def list_posts(user_id: str, *, platform: str = "instagram", limit: int = 20) -> list[dict[str, Any]]:
    cap = max(1, min(int(limit), 50))
    rows = await db.q(
        "SELECT * FROM social_posts WHERE user_id = %s AND platform = %s ORDER BY created_at DESC LIMIT %s",
        user_id, platform, cap,
    )
    return [_post_view(r) for r in rows]


async def insights(user_id: str, period: str = "7d") -> dict[str, Any]:
    days = 30 if period == "30d" else 7
    tok, meta = await _require_instagram(user_id)
    ig_id = meta["ig_user_id"]
    graph_base = _graph_base(meta)
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
        r_prof = await c.get(
            f"{graph_base}/{ig_id}",
            params={"fields": "username,followers_count,media_count", "access_token": tok},
        )
        if r_prof.status_code == 401:
            await connections.mark_reconnect(user_id, "instagram")
            raise ApiError(409, connections.RECONNECT_MSG.format(name="Instagram"), needs="reconnect")
        prof = r_prof.json() if r_prof.status_code == 200 else {}
        r_ins = await c.get(
            f"{graph_base}/{ig_id}/insights",
            params={"metric": "reach,profile_views", "period": "day", "access_token": tok},
        )
        ins_data = r_ins.json().get("data", []) if r_ins.status_code == 200 else []
    summary: dict[str, int] = {}
    for metric in ins_data:
        name = str(metric.get("name") or "")
        vals = [int(v.get("value") or 0) for v in (metric.get("values") or [])[-days:] if isinstance(v, dict)]
        if name:
            summary[name] = sum(vals)
    return {
        "username": prof.get("username") or meta.get("username"),
        "period": f"{days}d",
        "followers_count": prof.get("followers_count"),
        "media_count": prof.get("media_count"),
        "metrics": summary,
    }


# ---------- Canva per-user MCP ----------

async def canva_list_tools(user_id: str) -> list[dict[str, str]]:
    tok = await connections.access_token(user_id, "canva")
    async with streamablehttp_client(config.CANVA_MCP_URL, headers={"Authorization": f"Bearer {tok}"}) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            res = await s.list_tools()
            return [{"name": t.name, "description": (t.description or "")[:200]} for t in (res.tools or [])]


async def canva_call_tool(
    user_id: str,
    bot_id: str,
    tool_name: str,
    arguments: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    tok = await connections.access_token(user_id, "canva")
    async with streamablehttp_client(config.CANVA_MCP_URL, headers={"Authorization": f"Bearer {tok}"}) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            res = await s.call_tool(tool_name, arguments or {})
    texts = [getattr(c, "text", "") for c in (res.content or []) if getattr(c, "text", None)]
    combined = "\n".join(texts)

    # Persist any ephemeral Canva export URLs (24h expiry) into R1 owner-scoped artifacts.
    saved: list[dict[str, Any]] = []
    urls = list(dict.fromkeys(_CANVA_EXPORT_URL_RE.findall(combined)))[:5]
    if urls:
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as c:
            for i, url in enumerate(urls):
                try:
                    resp = await c.get(url)
                    if resp.status_code == 200 and resp.content:
                        fname = url.split("?")[0].rsplit("/", 1)[-1] or f"canva_export_{i+1}.png"
                        att = await artifacts.save_bytes(user_id=user_id, bot_id=bot_id, filename=fname, data=resp.content)
                        if att:
                            saved.append(att)
                except Exception:
                    continue
    return {"text": combined, "artifacts": saved}
