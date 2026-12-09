"""Tests for YouTube Data API v3 read/write tools and approval executors."""
import pytest
import respx

from bff import connections, youtube
from bff.errors import ApiError


@pytest.mark.anyio
async def test_youtube_channel_videos_and_comments_read(monkeypatch):
    async def _fake_tok(_uid, _prov):
        return "yt_tok_1"

    monkeypatch.setattr(connections, "access_token", _fake_tok)

    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{youtube.YT_API}/channels", params={"part": "snippet,statistics", "mine": "true"}).respond(
            200,
            json={"items": [{"id": "UC_1", "snippet": {"title": "Colorbox Official", "customUrl": "@colorbox"}, "statistics": {"subscriberCount": "1250", "viewCount": "54000", "videoCount": "12"}}]},
        )
        ch = await youtube.channel_overview("u1")
        assert ch["title"] == "Colorbox Official"
        assert ch["subscribers"] == 1250

        mock.get(f"{youtube.YT_API}/channels", params={"part": "contentDetails", "mine": "true"}).respond(
            200,
            json={"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UU_1"}}}]},
        )
        mock.get(f"{youtube.YT_API}/playlistItems").respond(
            200,
            json={"items": [{"contentDetails": {"videoId": "vid_99"}}]},
        )
        mock.get(f"{youtube.YT_API}/videos").respond(
            200,
            json={"items": [{"id": "vid_99", "snippet": {"title": "Koleksi Baru"}, "statistics": {"viewCount": "320", "likeCount": "15", "commentCount": "2"}, "status": {"privacyStatus": "public"}}]},
        )
        vids = await youtube.list_videos("u1", max_results=5)
        assert len(vids) == 1 and vids[0]["video_id"] == "vid_99" and vids[0]["views"] == 320

        mock.get(f"{youtube.YT_API}/commentThreads").respond(
            200,
            json={"items": [{"id": "th_1", "snippet": {"topLevelComment": {"id": "cm_1", "snippet": {"authorDisplayName": "Budi", "textOriginal": "Keren!", "likeCount": 3}}}}]},
        )
        comments = await youtube.list_comments("u1", "vid_99")
        assert len(comments) == 1 and comments[0]["comment_id"] == "cm_1" and comments[0]["text"] == "Keren!"


@pytest.mark.anyio
async def test_youtube_write_executors_reply_update_delete(monkeypatch):
    async def _fake_tok(_uid, _prov):
        return "yt_tok_1"

    monkeypatch.setattr(connections, "access_token", _fake_tok)

    with respx.mock(assert_all_called=True) as mock:
        mock.post(f"{youtube.YT_API}/comments").respond(200, json={"id": "rep_1"})
        res_rep = await youtube.reply_comment_now("u1", {"comment_id": "cm_1", "text": "Terima kasih Kak!"})
        assert "berhasil" in res_rep

        mock.get(f"{youtube.YT_API}/videos").respond(
            200,
            json={"items": [{"id": "vid_99", "snippet": {"title": "Old", "description": "Desc", "categoryId": "22"}, "status": {"privacyStatus": "private"}}]},
        )
        mock.put(f"{youtube.YT_API}/videos").respond(200, json={"id": "vid_99"})
        res_upd = await youtube.update_video_now("u1", {"video_id": "vid_99", "title": "New Title", "privacy_status": "unlisted"})
        assert "vid_99" in res_upd

        mock.delete(f"{youtube.YT_API}/videos").respond(204)
        res_del = await youtube.delete_video_now("u1", {"video_id": "vid_99"})
        assert "dihapus" in res_del


@pytest.mark.anyio
async def test_youtube_insufficient_scope_prompts_reconnect(monkeypatch):
    async def _fake_tok(_uid, _prov):
        return "yt_tok_old"

    monkeypatch.setattr(connections, "access_token", _fake_tok)

    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{youtube.YT_API}/channels").respond(
            403,
            json={"error": {"message": "Request had insufficient authentication scopes."}},
        )
        with pytest.raises(ApiError) as exc:
            await youtube.channel_overview("u1")
    assert exc.value.status == 409
    assert exc.value.extra.get("needs") == "reconnect"
