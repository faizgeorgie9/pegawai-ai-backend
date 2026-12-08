"""Tests for Speech-to-Text (STT) transcription endpoint and helper."""
import pytest
import respx
from httpx import ASGITransport, AsyncClient

from bff import auth, stt
from bff.main import app


@pytest.mark.anyio
async def test_stt_transcribe_endpoint_with_gemini_mock(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")

    async def _fake_load(_payload):
        return {"id": "user_stt", "email": "stt@pegawai.ai", "role": "admin", "name": "STT Tester", "is_active": True, "token_version": 0}

    monkeypatch.setattr(auth, "load_user_for_token", _fake_load)
    token = auth.create_token("user_stt", "stt@pegawai.ai", role="admin", name="STT Tester")
    hdr = {"Authorization": f"Bearer {token}"}

    url = f"{stt.GEMINI_API_BASE}/{stt.GEMINI_STT_MODEL}:generateContent"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        with respx.mock(assert_all_called=True) as mock:
            mock.post(url).respond(
                200,
                json={"candidates": [{"content": {"parts": [{"text": "Halo Siti, tolong cek stok baju."}]}}]},
            )
            r = await client.post(
                "/api/stt/transcribe",
                headers=hdr,
                files={"file": ("voice.mp3", b"ID3fakeaudio", "audio/mpeg")},
                data={"language": "id"},
            )
    assert r.status_code == 200
    body = r.json()
    assert body["text"] == "Halo Siti, tolong cek stok baju."
    assert body["provider"] == "gemini"
    assert body["mime"] == "audio/mp3"


@pytest.mark.anyio
async def test_stt_rejects_unsupported_mime_and_empty_file(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")

    async def _fake_load(_payload):
        return {"id": "user_stt", "email": "stt@pegawai.ai", "role": "admin", "name": "STT Tester", "is_active": True, "token_version": 0}

    monkeypatch.setattr(auth, "load_user_for_token", _fake_load)
    token = auth.create_token("user_stt", "stt@pegawai.ai", role="admin", name="STT Tester")
    hdr = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_empty = await client.post(
            "/api/stt/transcribe",
            headers=hdr,
            files={"file": ("empty.mp3", b"", "audio/mpeg")},
        )
        assert r_empty.status_code == 400

        r_bad = await client.post(
            "/api/stt/transcribe",
            headers=hdr,
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        assert r_bad.status_code == 415
