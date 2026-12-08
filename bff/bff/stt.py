"""Speech-to-Text (STT) transcription via Gemini multimodal API (zero local ffmpeg/whisper dependency)."""
import base64
import logging
import os
from typing import Any

import httpx

from .errors import ApiError

log = logging.getLogger("bff.stt")

MAX_STT_BYTES = 20 * 1024 * 1024  # 20 MB inline audio limit
GEMINI_STT_MODEL = os.environ.get("GEMINI_STT_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

ALLOWED_AUDIO_MIMES: dict[str, str] = {
    "audio/mpeg": "audio/mp3",
    "audio/mp3": "audio/mp3",
    "audio/wav": "audio/wav",
    "audio/x-wav": "audio/wav",
    "audio/ogg": "audio/ogg",
    "audio/opus": "audio/ogg",
    "audio/webm": "audio/webm",
    "audio/mp4": "audio/mp4",
    "audio/m4a": "audio/mp4",
    "audio/x-m4a": "audio/mp4",
    "audio/aac": "audio/aac",
    "audio/flac": "audio/flac",
}

EXT_TO_AUDIO_MIME: dict[str, str] = {
    ".mp3": "audio/mp3",
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
    ".oga": "audio/ogg",
    ".opus": "audio/ogg",
    ".webm": "audio/webm",
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",
    ".aac": "audio/aac",
    ".flac": "audio/flac",
}


def resolve_audio_mime(content_type: str | None, filename: str | None = None) -> str:
    ct = (content_type or "").split(";", 1)[0].strip().lower()
    if ct in ALLOWED_AUDIO_MIMES:
        return ALLOWED_AUDIO_MIMES[ct]
    name = (filename or "").strip().lower()
    for ext, mime in EXT_TO_AUDIO_MIME.items():
        if name.endswith(ext):
            return mime
    raise ApiError(
        415,
        "Format audio belum didukung. Gunakan MP3, WAV, OGG, WEBM, M4A, atau FLAC.",
    )


def _gemini_key() -> str:
    return (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()


async def transcribe_audio(
    data: bytes,
    *,
    content_type: str | None = None,
    filename: str | None = None,
    language: str = "",
) -> dict[str, Any]:
    """Transcribe spoken audio into plain text using Gemini multimodal generateContent."""
    if not data:
        raise ApiError(400, "Berkas audio kosong.")
    if len(data) > MAX_STT_BYTES:
        raise ApiError(413, "Ukuran audio terlalu besar (maksimal 20 MB).")

    mime = resolve_audio_mime(content_type, filename)
    api_key = _gemini_key()
    if not api_key:
        raise ApiError(503, "Layanan Speech-to-Text belum dikonfigurasi (GEMINI_API_KEY belum diisi).")

    lang_hint = f" Bahasa utama: {language.strip()}." if language and language.strip() else ""
    prompt = (
        "Transkripsikan ucapan dalam audio ini secara akurat kata demi kata. "
        "Kembalikan HANYA teks transkrip bersih tanpa komentar tambahan, tanda kutip, atau stempel waktu."
        f"{lang_hint}"
    )

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {
                        "inline_data": {
                            "mime_type": mime,
                            "data": base64.b64encode(data).decode("ascii"),
                        }
                    },
                ]
            }
        ],
        "generationConfig": {"temperature": 0.0},
    }

    url = f"{GEMINI_API_BASE}/{GEMINI_STT_MODEL}:generateContent"
    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, params={"key": api_key}, json=payload)
    except httpx.HTTPError as exc:
        log.warning("STT Gemini request error: %s", exc)
        raise ApiError(502, "Gagal menghubungi layanan Speech-to-Text.") from exc

    if resp.status_code != 200:
        log.warning("STT Gemini returned HTTP %s", resp.status_code)
        raise ApiError(502, "Layanan Speech-to-Text gagal memproses audio.")

    body = resp.json()
    candidates = body.get("candidates") or []
    parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
    text = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict)).strip()
    return {
        "text": text,
        "provider": "gemini",
        "model": GEMINI_STT_MODEL,
        "mime": mime,
        "bytes": len(data),
    }
