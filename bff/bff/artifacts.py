"""R1 Non-Text Run Artifacts: extract, validate (magic-byte + profile confinement), store, and stream media/documents."""
import base64
import codecs
import asyncio
import hashlib
import hmac
import json
import os
import re
import secrets
import struct
import time
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePath
from typing import Any, Iterable, Optional

from . import config, db, hermes
from .errors import ApiError

MAX_ARTIFACT_BYTES = 100 * 1024 * 1024  # 100 MB per file

MEDIA_TOOLS = frozenset({"image_generate", "text_to_speech", "video_generate"})

EXT_TO_MIME: dict[str, str] = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
    "mp4": "video/mp4",
    "webm": "video/webm",
    "mp3": "audio/mpeg",
    "ogg": "audio/ogg",
    "wav": "audio/wav",
    "pdf": "application/pdf",
    "md": "text/markdown",
    "txt": "text/plain",
    "csv": "text/csv",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "zip": "application/zip",
}

INLINE_SAFE_MIMES = frozenset({
    "image/png", "image/jpeg", "image/webp", "image/gif",
    "video/mp4", "video/webm",
    "audio/mpeg", "audio/ogg", "audio/wav",
    "application/pdf", "text/markdown", "text/plain", "text/csv",
})

_TEXT_EXTS = frozenset({"md", "txt", "csv"})
_OOXML_PREFIX = {
    "docx": "word/",
    "xlsx": "xl/",
    "pptx": "ppt/",
}

_BINARY_SIGNATURES_DISALLOWED_FOR_TEXT = (
    b"MZ",
    b"\x7fELF",
    b"%PDF-",
    b"\x89PNG\r\n\x1a\n",
    b"GIF87a",
    b"GIF89a",
    b"\xff\xd8\xff",
    b"PK\x03\x04",
    b"PK\x05\x06",
    b"RIFF",
    b"OggS",
    b"\x1a\x45\xdf\xa3",
    b"\xfe\xed\xfa\xce",
    b"\xfe\xed\xfa\xcf",
    b"\xcf\xfa\xed\xfe",
)

_MEDIA_TAG_RE = re.compile(
    r'MEDIA:(?:"([^"\r\n]+)"|\'([^\'\r\n]+)\'|([^\s"\'<>\[\]()]+))'
)
_MD_DATA_URL_RE = re.compile(
    r"!\[[^\]]*\]\(\s*data:[^;\s)]+;base64,[A-Za-z0-9+/=\s]+\)"
)
_BARE_DATA_URL_RE = re.compile(
    r"data:(?:image|audio|video)/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=]+"
)
_TOOL_PATH_KEYS = (
    "path", "file_path", "image_path", "audio_path", "video_path",
    "output_path", "artifact_path", "media_path", "filepath", "file", "output",
)


def strip_data_urls(text: str) -> str:
    """Remove embedded base64 data URLs (and markdown image wrappers) before persisting run output."""
    if not text:
        return text
    cleaned = _MD_DATA_URL_RE.sub("", text)
    cleaned = _BARE_DATA_URL_RE.sub("", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def strip_media_tags(text: str) -> str:
    """Remove raw MEDIA:<path> lines from human-facing chat messages once attachments are delivered separately."""
    if not text:
        return text
    cleaned = _MEDIA_TAG_RE.sub("", text)
    cleaned = "\n".join(line for line in cleaned.splitlines() if line.strip() != "" or False)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def extract_media_tags(text: str) -> list[str]:
    """Extract candidate paths from MEDIA:<path> tags in order of appearance."""
    if not text:
        return []
    out: list[str] = []
    for m in _MEDIA_TAG_RE.finditer(text):
        p = next((g for g in m.groups() if g), "")
        p = p.strip().rstrip(".,;")
        if p:
            out.append(p)
    return out


def extract_paths_from_tool_payload(payload: Any, tool_name: Optional[str] = None) -> list[str]:
    """Extract candidate artifact paths from a tool result object or text preview."""
    found: list[str] = []

    def _walk(obj: Any) -> None:
        if obj is None:
            return
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, str) and str(k).lower() in _TOOL_PATH_KEYS:
                    s = v.strip()
                    if s:
                        found.append(s)
                else:
                    _walk(v)
            return
        if isinstance(obj, list):
            for item in obj:
                _walk(item)
            return
        if isinstance(obj, str):
            found.extend(extract_media_tags(obj))
            stripped = obj.strip()
            if stripped.startswith("{") or stripped.startswith("["):
                try:
                    parsed = json.loads(stripped)
                    if isinstance(parsed, (dict, list)):
                        _walk(parsed)
                        return
                except Exception:
                    pass
            # Also collect explicit absolute paths mentioned in media tool previews
            if tool_name in MEDIA_TOOLS or any(hint in stripped for hint in ("/profiles/", "\\profiles\\", "/cache/", "\\cache\\")):
                for m in re.finditer(r'(?:"([^"\r\n]+)"|\'([^\'\r\n]+)\'|((?:[A-Za-z]:)?[\\/][^\s"\'<>\[\]()]+))', stripped):
                    cand = next((g for g in m.groups() if g), "").strip().rstrip(".,;:")
                    if cand:
                        found.append(cand)

    _walk(payload)
    # Deduplicate preserving order
    seen: set[str] = set()
    uniq: list[str] = []
    for p in found:
        if p not in seen:
            seen.add(p)
            uniq.append(p)
    return uniq


def _has_parent_traversal(raw_path: str) -> bool:
    if "\x00" in raw_path:
        return True
    parts = PurePath(raw_path.replace("\\", "/")).parts
    return ".." in parts


def resolve_in_profile(bot_id: str, raw_path: str) -> Optional[Path]:
    """Strictly resolve `raw_path` inside the bot's Hermes profile directory; reject escapes and symlinks."""
    if not raw_path or not isinstance(raw_path, str):
        return None
    s = raw_path.strip().strip("\"'")
    if not s or "://" in s or s.startswith("data:") or _has_parent_traversal(s):
        return None
    try:
        profile_root = hermes.profile_dir(bot_id).resolve(strict=False)
    except ApiError:
        return None

    candidate = Path(s) if os.path.isabs(s) else (profile_root / s)
    if candidate.name.startswith("."):
        return None
    try:
        if candidate.is_symlink() or not candidate.exists() or not candidate.is_file():
            return None
        resolved = candidate.resolve(strict=True)
    except OSError:
        return None

    if not resolved.is_relative_to(profile_root):
        return None

    # Reject any symlink intermediate segment inside the profile tree
    rel_parts = resolved.relative_to(profile_root).parts
    cur = profile_root
    for part in rel_parts:
        cur = cur / part
        if cur.name.startswith(".") or cur.is_symlink():
            return None
    return resolved


# ---------- pure-Python magic-byte verification & metadata ----------

def _png_dimensions(head: bytes) -> tuple[Optional[int], Optional[int]]:
    if len(head) >= 24 and head[12:16] == b"IHDR":
        w, h = struct.unpack(">II", head[16:24])
        if 0 < w <= 100_000 and 0 < h <= 100_000:
            return w, h
    return None, None


def _gif_dimensions(head: bytes) -> tuple[Optional[int], Optional[int]]:
    if len(head) >= 10:
        w, h = struct.unpack("<HH", head[6:10])
        if 0 < w <= 100_000 and 0 < h <= 100_000:
            return w, h
    return None, None


def _webp_dimensions(head: bytes) -> tuple[Optional[int], Optional[int]]:
    if len(head) < 20:
        return None, None
    chunk = head[12:16]
    if chunk == b"VP8X" and len(head) >= 30:
        w = 1 + int.from_bytes(head[24:27], "little")
        h = 1 + int.from_bytes(head[27:30], "little")
        return (w, h) if w > 0 and h > 0 else (None, None)
    if chunk == b"VP8L" and len(head) >= 25 and head[20] == 0x2F:
        bits = int.from_bytes(head[21:25], "little")
        w = (bits & 0x3FFF) + 1
        h = ((bits >> 14) & 0x3FFF) + 1
        return (w, h) if w > 0 and h > 0 else (None, None)
    if chunk == b"VP8 " and len(head) >= 30 and head[23:26] == b"\x9d\x01\x2a":
        w = struct.unpack("<H", head[26:28])[0] & 0x3FFF
        h = struct.unpack("<H", head[28:30])[0] & 0x3FFF
        return (w, h) if w > 0 and h > 0 else (None, None)
    return None, None


def _jpeg_dimensions(path: Path) -> tuple[Optional[int], Optional[int]]:
    sof_markers = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
    try:
        with path.open("rb") as f:
            if f.read(2) != b"\xff\xd8":
                return None, None
            while True:
                b = f.read(1)
                if not b:
                    return None, None
                if b != b"\xff":
                    continue
                while b == b"\xff":
                    b = f.read(1)
                if not b:
                    return None, None
                marker = b[0]
                if marker in (0xD8, 0xD9, 0x00) or (0xD0 <= marker <= 0xD7):
                    continue
                raw_len = f.read(2)
                if len(raw_len) < 2:
                    return None, None
                seg_len = struct.unpack(">H", raw_len)[0]
                if marker in sof_markers:
                    sof = f.read(5)
                    if len(sof) < 5:
                        return None, None
                    h, w = struct.unpack(">HH", sof[1:5])
                    return (w, h) if 0 < w <= 100_000 and 0 < h <= 100_000 else (None, None)
                if seg_len < 2:
                    return None, None
                f.seek(seg_len - 2, os.SEEK_CUR)
    except OSError:
        return None, None


def _mp4_duration_ms(path: Path) -> Optional[int]:
    """Read ISO BMFF moov/mvhd duration_ms when present."""
    try:
        size = path.stat().st_size
        with path.open("rb") as f:
            pos = 0
            while pos + 8 <= size:
                f.seek(pos)
                hdr = f.read(8)
                if len(hdr) < 8:
                    break
                box_size, box_type = struct.unpack(">I4s", hdr)
                if box_size == 1:
                    ext = f.read(8)
                    if len(ext) < 8:
                        break
                    box_size = struct.unpack(">Q", ext)[0]
                    hdr_len = 16
                elif box_size == 0:
                    box_size = size - pos
                    hdr_len = 8
                else:
                    hdr_len = 8
                if box_size < hdr_len:
                    break
                if box_type == b"moov":
                    end = min(pos + box_size, size)
                    cpos = pos + hdr_len
                    while cpos + 8 <= end:
                        f.seek(cpos)
                        chdr = f.read(8)
                        if len(chdr) < 8:
                            break
                        csize, ctype = struct.unpack(">I4s", chdr)
                        if csize < 8:
                            break
                        if ctype == b"mvhd":
                            mvhd = f.read(32)
                            if len(mvhd) >= 20:
                                ver = mvhd[0]
                                if ver == 0 and len(mvhd) >= 20:
                                    timescale, duration = struct.unpack(">II", mvhd[12:20])
                                    if timescale > 0:
                                        return int((duration * 1000) / timescale)
                                elif ver == 1 and len(mvhd) >= 32:
                                    timescale, duration = struct.unpack(">IQ", mvhd[20:32])
                                    if timescale > 0:
                                        return int((duration * 1000) / timescale)
                            return None
                        cpos += csize
                    return None
                pos += box_size
    except OSError:
        return None
    return None


def _wav_duration_ms(path: Path) -> Optional[int]:
    try:
        size = path.stat().st_size
        with path.open("rb") as f:
            hdr = f.read(12)
            if len(hdr) < 12 or hdr[:4] != b"RIFF" or hdr[8:12] != b"WAVE":
                return None
            byte_rate = 0
            data_bytes = 0
            pos = 12
            while pos + 8 <= size:
                f.seek(pos)
                ch = f.read(8)
                if len(ch) < 8:
                    break
                cid = ch[:4]
                csize = struct.unpack("<I", ch[4:8])[0]
                if cid == b"fmt " and csize >= 16:
                    fmt = f.read(16)
                    if len(fmt) >= 12:
                        byte_rate = struct.unpack("<I", fmt[8:12])[0]
                elif cid == b"data":
                    data_bytes = csize
                pos += 8 + csize + (csize & 1)
            if byte_rate > 0 and data_bytes > 0:
                return int((data_bytes * 1000) / byte_rate)
    except OSError:
        return None
    return None


def _is_valid_utf8_text(path: Path, head: bytes) -> bool:
    for sig in _BINARY_SIGNATURES_DISALLOWED_FOR_TEXT:
        if head.startswith(sig):
            return False
    dec = codecs.getincrementaldecoder("utf-8")("strict")
    try:
        with path.open("rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                if b"\x00" in chunk:
                    return False
                dec.decode(chunk, final=False)
            dec.decode(b"", final=True)
        return True
    except (OSError, UnicodeDecodeError):
        return False


def _is_valid_mp3(head: bytes) -> bool:
    if head.startswith(b"ID3"):
        return True
    if len(head) >= 4 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0:
        layer = (head[1] >> 1) & 0x03
        version = (head[1] >> 3) & 0x03
        bitrate_idx = (head[2] >> 4) & 0x0F
        sample_idx = (head[2] >> 2) & 0x03
        return layer != 0 and version != 1 and bitrate_idx != 0x0F and sample_idx != 0x03
    return False


def inspect_file(path: Path) -> Optional[dict]:
    """Validate file size, allowed extension, and actual magic bytes/structure. Returns metadata or None."""
    try:
        st = path.stat()
    except OSError:
        return None
    if not path.is_file() or st.st_size > MAX_ARTIFACT_BYTES:
        return None

    ext = path.suffix.lower().lstrip(".")
    mime = EXT_TO_MIME.get(ext)
    if not mime:
        return None

    try:
        with path.open("rb") as f:
            head = f.read(4096)
    except OSError:
        return None

    if ext not in _TEXT_EXTS and not head:
        return None

    width: Optional[int] = None
    height: Optional[int] = None
    duration_ms: Optional[int] = None

    if ext == "png":
        if not head.startswith(b"\x89PNG\r\n\x1a\n"):
            return None
        width, height = _png_dimensions(head)
    elif ext in ("jpg", "jpeg"):
        if not head.startswith(b"\xff\xd8\xff"):
            return None
        width, height = _jpeg_dimensions(path)
    elif ext == "gif":
        if head[:6] not in (b"GIF87a", b"GIF89a"):
            return None
        width, height = _gif_dimensions(head)
    elif ext == "webp":
        if len(head) < 16 or head[:4] != b"RIFF" or head[8:12] != b"WEBP":
            return None
        width, height = _webp_dimensions(head)
    elif ext == "mp4":
        if len(head) < 12 or head[4:8] != b"ftyp":
            return None
        duration_ms = _mp4_duration_ms(path)
    elif ext == "webm":
        lower_head = head[:128].lower()
        if not head.startswith(b"\x1a\x45\xdf\xa3") or (b"webm" not in lower_head and b"matroska" not in lower_head):
            return None
    elif ext == "mp3":
        if not _is_valid_mp3(head):
            return None
    elif ext == "ogg":
        if not head.startswith(b"OggS"):
            return None
    elif ext == "wav":
        if len(head) < 12 or head[:4] != b"RIFF" or head[8:12] != b"WAVE":
            return None
        duration_ms = _wav_duration_ms(path)
    elif ext == "pdf":
        if not head.startswith(b"%PDF-"):
            return None
    elif ext in ("zip", "docx", "xlsx", "pptx"):
        if not head.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
            return None
        try:
            with zipfile.ZipFile(path, "r") as zf:
                names = zf.namelist()
        except (OSError, zipfile.BadZipFile):
            return None
        if ext in _OOXML_PREFIX:
            req_prefix = _OOXML_PREFIX[ext]
            if "[Content_Types].xml" not in names or not any(n.startswith(req_prefix) for n in names):
                return None
    elif ext in _TEXT_EXTS:
        if not _is_valid_utf8_text(path, head):
            return None
    else:
        return None

    return {
        "ext": ext,
        "mime": mime,
        "bytes": st.st_size,
        "width": width,
        "height": height,
        "duration_ms": duration_ms,
    }


def _safe_filename(name: str, ext: str) -> str:
    stem = Path(name).stem
    clean_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._") or "artifact"
    clean_stem = clean_stem[:96]
    return f"{clean_stem}.{ext}"


def _safe_dir_segment(val: str, fallback: str) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", (val or "")).strip("._")
    return (s or fallback)[:64]


def _copy_and_hash(src: Path, dest: Path) -> tuple[int, str]:
    """Copy `src` to `dest` leaving `src` untouched, enforcing MAX_ARTIFACT_BYTES and returning (bytes, sha256)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256()
    total = 0
    try:
        with src.open("rb") as fin, dest.open("wb") as fout:
            while True:
                chunk = fin.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_ARTIFACT_BYTES:
                    raise ValueError("Artifact exceeds maximum size limit")
                h.update(chunk)
                fout.write(chunk)
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    return total, h.hexdigest()


def attachment_view(row: dict) -> dict:
    """Public attachment metadata returned in SSE done and GET /api/runs/{id}."""
    aid = str(row["id"])
    item: dict[str, Any] = {
        "id": aid,
        "name": row["name"],
        "mime": row["mime"],
        "bytes": int(row["bytes"]),
        "url": f"/api/artifacts/{aid}",
    }
    if row.get("width") is not None:
        item["width"] = int(row["width"])
    if row.get("height") is not None:
        item["height"] = int(row["height"])
    if row.get("duration_ms") is not None:
        item["duration_ms"] = int(row["duration_ms"])
    if str(row.get("mime", "")).startswith("image/"):
        item["thumb_url"] = f"/api/artifacts/{aid}"
    return item


async def save_from_run(
    *,
    user_id: str,
    bot_id: str,
    run_id: str,
    session_id: Optional[str],
    candidate_paths: Iterable[str],
) -> list[dict]:
    """Validate, copy (preserving Hermes originals), and record artifacts generated by a run."""
    if not user_id or not bot_id:
        return []

    seen_resolved: set[Path] = set()
    saved_attachments: list[dict] = []
    art_root = config.BFF_ARTIFACT_DIR.resolve(strict=False)
    user_seg = _safe_dir_segment(user_id, "user")
    run_seg = _safe_dir_segment(run_id, "run")

    for raw in candidate_paths:
        resolved = resolve_in_profile(bot_id, raw)
        if not resolved or resolved in seen_resolved:
            continue
        seen_resolved.add(resolved)

        meta = await asyncio.to_thread(inspect_file, resolved)
        if not meta:
            continue

        aid = f"art_{uuid.uuid4().hex[:20]}"
        safe_name = _safe_filename(resolved.name, meta["ext"])
        dest = art_root / user_seg / run_seg / f"{aid}_{safe_name}"
        try:
            byte_count, digest = await asyncio.to_thread(_copy_and_hash, resolved, dest)
        except Exception:
            continue

        row = await db.q1(
            """
            INSERT INTO artifacts
                (id, user_id, bot_id, run_id, session_id, name, mime, bytes, sha256, width, height, duration_ms, storage_path)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id, user_id, bot_id, run_id, session_id, name, mime, bytes, sha256, width, height, duration_ms, created_at
            """,
            aid, user_id, bot_id, str(run_id), session_id,
            safe_name, meta["mime"], byte_count, digest,
            meta["width"], meta["height"], meta["duration_ms"], str(dest),
        )
        if row:
            saved_attachments.append(attachment_view(row))

    return saved_attachments


async def save_bytes(
    *,
    user_id: str,
    bot_id: str,
    filename: str,
    data: bytes,
    run_id: Optional[str] = None,
    session_id: Optional[str] = None,
) -> Optional[dict]:
    """Validate (magic-bytes), store, and record a downloaded artifact (e.g. Canva export)."""
    if not user_id or not bot_id or not data or len(data) > MAX_ARTIFACT_BYTES:
        return None
    import tempfile
    suffix = Path(filename or "export.bin").suffix[:10]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(data)
        tmp_path = Path(tmp.name)
    try:
        meta = inspect_file(tmp_path)
        if not meta:
            return None
        aid = f"art_{uuid.uuid4().hex[:20]}"
        safe_name = _safe_filename(filename or f"export{meta['ext']}", meta["ext"])
        art_root = config.BFF_ARTIFACT_DIR.resolve(strict=False)
        dest = art_root / _safe_dir_segment(user_id, "user") / _safe_dir_segment(run_id or "canva", "canva") / f"{aid}_{safe_name}"
        byte_count, digest = _copy_and_hash(tmp_path, dest)
    finally:
        tmp_path.unlink(missing_ok=True)

    row = await db.q1(
        """
        INSERT INTO artifacts
            (id, user_id, bot_id, run_id, session_id, name, mime, bytes, sha256, width, height, duration_ms, storage_path)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id, user_id, bot_id, run_id, session_id, name, mime, bytes, sha256, width, height, duration_ms, created_at
        """,
        aid, user_id, bot_id, run_id, session_id,
        safe_name, meta["mime"], byte_count, digest,
        meta["width"], meta["height"], meta["duration_ms"], str(dest),
    )
    return attachment_view(row) if row else None


OUTPUT_KINDS = ("image", "video", "audio", "document", "table")

_KIND_MIMES: dict[str, tuple[str, ...]] = {
    "image": ("image/png", "image/jpeg", "image/webp", "image/gif"),
    "video": ("video/mp4", "video/webm"),
    "audio": ("audio/mpeg", "audio/ogg", "audio/wav"),
    "table": ("text/csv", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
}


def output_kind(mime: str) -> str:
    """Classify artifact MIME into frontend `#/output` kind (`image|video|audio|table|document`)."""
    m = (mime or "").lower()
    for kind, mimes in _KIND_MIMES.items():
        if m in mimes:
            return kind
    return "document"


def _encode_cursor(created_at: Any, aid: str) -> str:
    iso = created_at.isoformat() if hasattr(created_at, "isoformat") else str(created_at)
    raw = f"{iso}|{aid}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode_cursor(cursor: str) -> tuple[datetime, str]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        iso, aid = decoded.split("|", 1)
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        if not aid:
            raise ValueError("empty id")
        return dt, aid
    except Exception:
        raise ApiError(400, "Kursor halaman tidak valid")


async def list_artifacts(
    user_id: str,
    bot_id: Optional[str] = None,
    session_id: Optional[str] = None,
    kind: Optional[str] = None,
    before: Optional[str] = None,
    limit: int = 24,
) -> dict[str, Any]:
    """List artifacts owned by `user_id` with Output filters, per-type counts, and opaque cursor pagination."""
    if kind is not None and kind != "" and kind not in OUTPUT_KINDS:
        raise ApiError(400, "Jenis berkas tidak dikenal")
    kind = kind or None
    limit = max(1, min(int(limit), 100))

    cursor_dt: Optional[datetime] = None
    cursor_id: Optional[str] = None
    if before:
        cursor_dt, cursor_id = _decode_cursor(before)

    base_rows = await db.q(
        """
        SELECT id, bot_id, run_id, session_id, name, mime, bytes, sha256, width, height, duration_ms, created_at
        FROM artifacts
        WHERE user_id = %s
          AND (%s::text IS NULL OR bot_id = %s)
          AND (%s::text IS NULL OR session_id = %s)
        ORDER BY created_at DESC, id DESC
        """,
        user_id, bot_id, bot_id, session_id, session_id,
    )

    counts = {k: 0 for k in OUTPUT_KINDS}
    filtered: list[dict] = []
    for r in base_rows:
        rk = output_kind(r["mime"])
        counts[rk] += 1
        if kind and rk != kind:
            continue
        if cursor_dt is not None and cursor_id is not None:
            rc = r["created_at"]
            if isinstance(rc, str):
                rc = datetime.fromisoformat(rc)
            if rc.tzinfo is None:
                rc = rc.replace(tzinfo=timezone.utc)
            if (rc, str(r["id"])) >= (cursor_dt, cursor_id):
                continue
        filtered.append(r)

    page_rows = filtered[:limit]
    has_more = len(filtered) > limit
    next_cursor = _encode_cursor(page_rows[-1]["created_at"], str(page_rows[-1]["id"])) if (has_more and page_rows) else None

    run_meta: dict[str, dict[str, Optional[str]]] = {}
    run_ids = list({str(r["run_id"]) for r in page_rows if r.get("run_id")})
    if run_ids:
        try:
            rm_rows = await db.q(
                "SELECT id::text AS id, group_id::text AS group_id, task_id::text AS task_id "
                "FROM runs WHERE user_id = %s AND id::text = ANY(%s)",
                user_id, run_ids,
            )
            for rr in rm_rows:
                run_meta[str(rr["id"])] = {"group_id": rr.get("group_id"), "task_id": rr.get("task_id")}
        except Exception:
            run_meta = {}

    items: list[dict] = []
    for r in page_rows:
        rm = run_meta.get(str(r.get("run_id") or ""), {})
        items.append({
            **attachment_view(r),
            "bot_id": r["bot_id"],
            "run_id": r["run_id"],
            "session_id": r["session_id"],
            "group_id": rm.get("group_id"),
            "task_id": rm.get("task_id"),
            "sha256": r["sha256"],
            "created_at": r["created_at"],
        })
    return {"items": items, "next": next_cursor, "counts": counts}


def _stream_link_secret() -> bytes:
    secret = (getattr(config, "JWT_SECRET", "") or getattr(config, "CONNECTIONS_KEY", "")).strip()
    if not secret:
        raise ApiError(503, "Konfigurasi penanda berkas belum siap.")
    return secret.encode("utf-8")


async def mint_stream_link(artifact_id: str, user_id: str, ttl_seconds: int = 300) -> dict[str, str]:
    """Create a 5-minute HMAC-signed streaming URL for <video>/<audio> players without exposing JWTs or public tokens."""
    await get_owned_artifact(artifact_id, user_id)
    exp = int(time.time()) + max(30, min(int(ttl_seconds), 3600))
    msg = f"stream:{artifact_id}:{exp}".encode("utf-8")
    sig = hmac.new(_stream_link_secret(), msg, hashlib.sha256).hexdigest()
    expires_at = datetime.fromtimestamp(exp, tz=timezone.utc).isoformat()
    return {
        "url": f"/bff/api/artifacts/{artifact_id}/stream?exp={exp}&sig={sig}",
        "expires_at": expires_at,
    }


async def verify_stream_link(artifact_id: str, exp: int, sig: str) -> tuple[dict, Path]:
    """Verify HMAC signature and expiry for `/api/artifacts/{id}/stream`, returning row + path or 404."""
    if not sig or exp < int(time.time()):
        raise ApiError(404, "Tautan berkas sudah kedaluwarsa")
    expected = hmac.new(_stream_link_secret(), f"stream:{artifact_id}:{exp}".encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        raise ApiError(404, "Tautan berkas tidak valid")
    row = await db.q1(
        "SELECT id, name, mime, bytes, storage_path FROM artifacts WHERE id = %s",
        artifact_id,
    )
    if not row:
        raise ApiError(404, "Berkas tidak ditemukan")
    return row, _verified_storage_path(row["storage_path"])


async def list_for_run(run_id: str, user_id: str) -> list[dict]:
    """Return ordered attachment views belonging to an owned run."""
    rows = await db.q(
        """
        SELECT id, name, mime, bytes, width, height, duration_ms
        FROM artifacts
        WHERE run_id = %s AND user_id = %s
        ORDER BY created_at ASC, id ASC
        """,
        str(run_id), user_id,
    )
    return [attachment_view(r) for r in rows]


async def get_owned_artifact(artifact_id: str, user_id: str) -> tuple[dict, Path]:
    """Fetch artifact row owned by `user_id` and its verified path inside BFF_ARTIFACT_DIR; else 404."""
    row = await db.q1(
        """
        SELECT id, user_id, bot_id, run_id, session_id, name, mime, bytes, sha256, width, height, duration_ms, storage_path, created_at
        FROM artifacts
        WHERE id = %s AND user_id = %s
        """,
        artifact_id, user_id,
    )
    if not row:
        raise ApiError(404, "Berkas tidak ditemukan")
    path = _verified_storage_path(row["storage_path"])
    return row, path


def _verified_storage_path(storage_path: str) -> Path:
    root = config.BFF_ARTIFACT_DIR.resolve(strict=False)
    try:
        p = Path(storage_path).resolve(strict=True)
    except OSError:
        raise ApiError(404, "Berkas tidak ditemukan")
    if not p.is_file() or not p.is_relative_to(root):
        raise ApiError(404, "Berkas tidak ditemukan")
    return p


async def mint_public_token(artifact_id: str, user_id: str, ttl_hours: int = 24) -> dict:
    """Create a 24-hour unguessable public URL for an owned artifact (used only for R2 Instagram publishing)."""
    ttl_hours = max(1, min(int(ttl_hours), 72))
    token = secrets.token_urlsafe(32)
    row = await db.q1(
        """
        UPDATE artifacts
        SET public_token = %s,
            public_expires_at = now() + make_interval(hours => %s)
        WHERE id = %s AND user_id = %s
        RETURNING id, public_token, public_expires_at
        """,
        token, ttl_hours, artifact_id, user_id,
    )
    if not row:
        raise ApiError(404, "Berkas tidak ditemukan")
    rel_url = f"/api/public/artifacts/{row['public_token']}"
    full_url = f"{config.PUBLIC_BASE_URL}/bff{rel_url}" if config.PUBLIC_BASE_URL else rel_url
    return {
        "id": row["id"],
        "token": row["public_token"],
        "path": rel_url,
        "url": full_url,
        "expires_at": row["public_expires_at"],
    }


async def get_public_artifact(token: str) -> tuple[dict, Path]:
    """Resolve an unexpired public_token into an artifact row + file path, or raise 404."""
    if not token or len(token) < 16 or len(token) > 128:
        raise ApiError(404, "Berkas tidak ditemukan")
    row = await db.q1(
        """
        SELECT id, name, mime, bytes, storage_path, public_expires_at
        FROM artifacts
        WHERE public_token = %s AND public_expires_at IS NOT NULL AND public_expires_at > now()
        """,
        token,
    )
    if not row:
        raise ApiError(404, "Berkas tidak ditemukan atau tautan sudah kedaluwarsa")
    return row, _verified_storage_path(row["storage_path"])


def parse_byte_range(range_header: Optional[str], total_size: int) -> Optional[tuple[int, int]]:
    """Parse HTTP `Range: bytes=...` header. Returns None if no Range header, (start, end) if valid, else raises ValueError."""
    if not range_header:
        return None
    hdr = range_header.strip()
    if not hdr.lower().startswith("bytes="):
        raise ValueError("Unsupported range unit")
    spec = hdr[6:].strip()
    if "," in spec or "-" not in spec:
        raise ValueError("Invalid range spec")
    start_s, end_s = spec.split("-", 1)
    start_s, end_s = start_s.strip(), end_s.strip()
    if total_size <= 0:
        raise ValueError("Empty resource")
    if start_s == "":
        suffix = int(end_s)
        if suffix <= 0:
            raise ValueError("Invalid suffix length")
        start = max(0, total_size - suffix)
        end = total_size - 1
    elif end_s == "":
        start = int(start_s)
        end = total_size - 1
    else:
        start = int(start_s)
        end = min(int(end_s), total_size - 1)
    if start < 0 or start > end or start >= total_size:
        raise ValueError("Unsatisfiable range")
    return start, end
