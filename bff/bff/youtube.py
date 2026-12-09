"""YouTube Data API v3 integration: channel analytics, video listing, comment reading/replying, update, delete, and upload."""
import json
import logging
from typing import Any

import httpx

from . import actions, artifacts, connections
from .errors import ApiError

log = logging.getLogger("bff.youtube")

YT_API = "https://www.googleapis.com/youtube/v3"
YT_UPLOAD_API = "https://www.googleapis.com/upload/youtube/v3/videos"
HTTP_TIMEOUT = 25.0


async def _yt_headers(user_id: str) -> dict[str, str]:
    tok = await connections.access_token(user_id, "youtube")
    return {"Authorization": f"Bearer {tok}"}


async def _check_status(user_id: str, resp: httpx.Response, action_label: str) -> None:
    if resp.status_code == 401:
        await connections.mark_reconnect(user_id, "youtube")
        raise ApiError(409, connections.RECONNECT_MSG.format(name="YouTube"), needs="reconnect")
    if resp.status_code == 403:
        msg = ""
        try:
            msg = str(((resp.json().get("error") or {}).get("message")) or "")
        except Exception:
            pass
        if "insufficient" in msg.lower() or "scope" in msg.lower() or "permission" in msg.lower():
            raise ApiError(
                409,
                "Izin YouTube saat ini masih terbatas (upload-only). Putuskan lalu Hubungkan ulang YouTube di halaman Aplikasi agar izin baca/balas komentar & kelola video aktif.",
                needs="reconnect",
            )
        raise ApiError(403, f"YouTube menolak akses saat {action_label}: {msg or 'Forbidden'}")
    if resp.status_code >= 400:
        raise ApiError(502, f"Gagal {action_label} di YouTube (HTTP {resp.status_code}).")


async def channel_overview(user_id: str) -> dict[str, Any]:
    """Read the connected YouTube channel's profile and statistics."""
    hdr = await _yt_headers(user_id)
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
        r = await c.get(f"{YT_API}/channels", headers=hdr, params={"part": "snippet,statistics", "mine": "true"})
    await _check_status(user_id, r, "membaca statistik channel")
    items = r.json().get("items") or []
    if not items:
        raise ApiError(404, "Channel YouTube tidak ditemukan pada akun Google ini.")
    ch = items[0]
    snip = ch.get("snippet") or {}
    stats = ch.get("statistics") or {}
    return {
        "channel_id": ch.get("id"),
        "title": snip.get("title") or "",
        "handle": snip.get("customUrl") or "",
        "description": (snip.get("description") or "")[:400],
        "subscribers": int(stats.get("subscriberCount") or 0),
        "total_views": int(stats.get("viewCount") or 0),
        "video_count": int(stats.get("videoCount") or 0),
    }


async def list_videos(user_id: str, max_results: int = 10) -> list[dict[str, Any]]:
    """List recent uploaded videos on the user's YouTube channel with views/likes/comments."""
    cap = max(1, min(int(max_results), 25))
    hdr = await _yt_headers(user_id)
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
        r_ch = await c.get(f"{YT_API}/channels", headers=hdr, params={"part": "contentDetails", "mine": "true"})
        await _check_status(user_id, r_ch, "membaca daftar video")
        items = r_ch.json().get("items") or []
        if not items:
            return []
        uploads_id = (((items[0].get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")) or ""
        if not uploads_id:
            return []
        r_pl = await c.get(
            f"{YT_API}/playlistItems",
            headers=hdr,
            params={"part": "contentDetails", "playlistId": uploads_id, "maxResults": cap},
        )
        await _check_status(user_id, r_pl, "membaca playlist unggahan")
        vids = [
            str((it.get("contentDetails") or {}).get("videoId") or "")
            for it in (r_pl.json().get("items") or [])
        ]
        vids = [v for v in vids if v]
        if not vids:
            return []
        r_v = await c.get(
            f"{YT_API}/videos",
            headers=hdr,
            params={"part": "snippet,statistics,status", "id": ",".join(vids)},
        )
        await _check_status(user_id, r_v, "membaca detail video")
        out: list[dict[str, Any]] = []
        for v in r_v.json().get("items") or []:
            sn = v.get("snippet") or {}
            st = v.get("statistics") or {}
            su = v.get("status") or {}
            out.append({
                "video_id": v.get("id"),
                "title": sn.get("title") or "",
                "published_at": sn.get("publishedAt") or "",
                "privacy": su.get("privacyStatus") or "",
                "views": int(st.get("viewCount") or 0),
                "likes": int(st.get("likeCount") or 0),
                "comments": int(st.get("commentCount") or 0),
                "url": f"https://youtu.be/{v.get('id')}",
            })
        return out


async def list_comments(user_id: str, video_id: str, max_results: int = 20) -> list[dict[str, Any]]:
    """Read top-level comments on a YouTube video."""
    vid = (video_id or "").strip()
    if not vid:
        raise ApiError(400, "video_id wajib diisi.")
    cap = max(1, min(int(max_results), 50))
    hdr = await _yt_headers(user_id)
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
        r = await c.get(
            f"{YT_API}/commentThreads",
            headers=hdr,
            params={"part": "snippet", "videoId": vid, "maxResults": cap, "order": "time"},
        )
    await _check_status(user_id, r, "membaca komentar video")
    out: list[dict[str, Any]] = []
    for it in r.json().get("items") or []:
        top = ((it.get("snippet") or {}).get("topLevelComment")) or {}
        sn = top.get("snippet") or {}
        out.append({
            "comment_id": top.get("id") or it.get("id"),
            "author": sn.get("authorDisplayName") or "",
            "text": sn.get("textOriginal") or sn.get("textDisplay") or "",
            "likes": int(sn.get("likeCount") or 0),
            "published_at": sn.get("publishedAt") or "",
        })
    return out


# ---------- Risky write actions (always go through actions.py approval cards) ----------

async def request_reply_comment(user_id: str, comment_id: str, text: str, source: dict | None = None) -> dict:
    cid, msg = (comment_id or "").strip(), (text or "").strip()
    if not cid or not msg:
        raise ApiError(400, "comment_id dan isi balasan wajib diisi.")
    await connections.access_token(user_id, "youtube")
    summary = f"Balas komentar YouTube ({cid[:12]}…): \"{msg[:80]}\""
    return await actions.create(user_id, "youtube_reply_comment", summary, {"comment_id": cid, "text": msg}, source)


async def reply_comment_now(user_id: str, payload: dict) -> str:
    hdr = await _yt_headers(user_id)
    body = {"snippet": {"parentId": payload["comment_id"], "textOriginal": payload["text"]}}
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
        r = await c.post(f"{YT_API}/comments", headers=hdr, params={"part": "snippet"}, json=body)
    await _check_status(user_id, r, "membalas komentar")
    return "Balasan komentar YouTube berhasil dikirim."


async def request_update_video(
    user_id: str,
    video_id: str,
    *,
    title: str = "",
    description: str | None = None,
    privacy_status: str | None = None,
    source: dict | None = None,
) -> dict:
    vid = (video_id or "").strip()
    if not vid:
        raise ApiError(400, "video_id wajib diisi.")
    if privacy_status and privacy_status not in ("private", "unlisted", "public"):
        raise ApiError(400, "privacy_status harus private, unlisted, atau public.")
    await connections.access_token(user_id, "youtube")
    summary = f"Perbarui video YouTube {vid}" + (f" → \"{title[:60]}\"" if title else "")
    payload = {"video_id": vid, "title": title.strip(), "description": description, "privacy_status": privacy_status}
    return await actions.create(user_id, "youtube_update_video", summary, payload, source)


async def update_video_now(user_id: str, payload: dict) -> str:
    vid = payload["video_id"]
    hdr = await _yt_headers(user_id)
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
        r_cur = await c.get(f"{YT_API}/videos", headers=hdr, params={"part": "snippet,status", "id": vid})
        await _check_status(user_id, r_cur, "membaca video")
        items = r_cur.json().get("items") or []
        if not items:
            raise ApiError(404, "Video YouTube tidak ditemukan.")
        cur_sn = items[0].get("snippet") or {}
        cur_st = items[0].get("status") or {}
        body: dict[str, Any] = {
            "id": vid,
            "snippet": {
                "title": payload.get("title") or cur_sn.get("title") or "Untitled",
                "description": cur_sn.get("description", "") if payload.get("description") is None else payload["description"],
                "categoryId": cur_sn.get("categoryId") or "22",
            },
            "status": {
                "privacyStatus": payload.get("privacy_status") or cur_st.get("privacyStatus") or "private",
            },
        }
        r_put = await c.put(f"{YT_API}/videos", headers=hdr, params={"part": "snippet,status"}, json=body)
    await _check_status(user_id, r_put, "memperbarui video")
    return f"Video YouTube {vid} berhasil diperbarui."


async def request_delete_video(user_id: str, video_id: str, source: dict | None = None) -> dict:
    vid = (video_id or "").strip()
    if not vid:
        raise ApiError(400, "video_id wajib diisi.")
    await connections.access_token(user_id, "youtube")
    summary = f"Hapus permanen video YouTube {vid} (https://youtu.be/{vid})"
    return await actions.create(user_id, "youtube_delete_video", summary, {"video_id": vid}, source)


async def delete_video_now(user_id: str, payload: dict) -> str:
    vid = payload["video_id"]
    hdr = await _yt_headers(user_id)
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as c:
        r = await c.delete(f"{YT_API}/videos", headers=hdr, params={"id": vid})
    await _check_status(user_id, r, "menghapus video")
    return f"Video YouTube {vid} telah dihapus."


async def request_upload_video(
    user_id: str,
    artifact_id: str,
    title: str,
    description: str = "",
    privacy_status: str = "private",
    source: dict | None = None,
) -> dict:
    aid, ttl = (artifact_id or "").strip(), (title or "").strip()
    if not aid or not ttl:
        raise ApiError(400, "artifact_id dan judul video wajib diisi.")
    priv = (privacy_status or "private").strip().lower()
    if priv not in ("private", "unlisted", "public"):
        priv = "private"
    row, _ = await artifacts.get_owned_artifact(aid, user_id)
    if not str(row.get("mime") or "").startswith("video/"):
        raise ApiError(400, "Berkas yang dipilih bukan video.")
    await connections.access_token(user_id, "youtube")
    summary = f"Unggah video YouTube ({priv}): \"{ttl[:70]}\""
    payload = {"artifact_id": aid, "title": ttl, "description": description, "privacy_status": priv}
    return await actions.create(user_id, "youtube_upload_video", summary, payload, source)


async def upload_video_now(user_id: str, payload: dict) -> str:
    row, path = await artifacts.get_owned_artifact(payload["artifact_id"], user_id)
    video_bytes = path.read_bytes()
    mime = str(row.get("mime") or "video/mp4")
    meta = {
        "snippet": {"title": payload["title"], "description": payload.get("description") or "", "categoryId": "22"},
        "status": {"privacyStatus": payload.get("privacy_status") or "private"},
    }
    boundary = "pegawai_ai_yt_boundary"
    body = (
        f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
        f"{json.dumps(meta)}\r\n"
        f"--{boundary}\r\nContent-Type: {mime}\r\n\r\n"
    ).encode("utf-8") + video_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

    hdr = await _yt_headers(user_id)
    hdr["Content-Type"] = f"multipart/related; boundary={boundary}"
    async with httpx.AsyncClient(timeout=120.0) as c:
        r = await c.post(YT_UPLOAD_API, headers=hdr, params={"uploadType": "multipart", "part": "snippet,status"}, content=body)
    await _check_status(user_id, r, "mengunggah video")
    vid = r.json().get("id") or ""
    return f"Video berhasil diunggah ke YouTube: https://youtu.be/{vid}" if vid else "Video berhasil diunggah ke YouTube."
