"""Version and configuration snapshot recorded on every run (for experiment repeatability).
Every value is read from a real source; anything that cannot be read becomes UNKNOWN. Nothing is guessed."""
import asyncio
import hashlib
import subprocess

from ruamel.yaml import YAML

from . import hermes
from .errors import ApiError

UNKNOWN = "tidak diketahui"
_cache: dict[str, str] = {}
_MODEL_MTIME_CACHE: dict[str, tuple[str, int, tuple[str, str]]] = {}
_SOUL_MTIME_CACHE: dict[str, tuple[str, int, str]] = {}


async def hermes_version() -> str:
    """`version` of the gateway's GET /health. Cached after the first successful read."""
    if "hermes" in _cache:
        return _cache["hermes"]
    try:
        r = await hermes.client.get("/health", timeout=3)
        v = r.json().get("version") if r.status_code == 200 else None
    except Exception:
        v = None
    if isinstance(v, str) and v.strip():
        _cache["hermes"] = v.strip()[:40]
        return _cache["hermes"]
    return UNKNOWN


def bff_commit() -> str | None:
    """Short git commit of this BFF, read once. None when git or the repo is not available."""
    if "commit" not in _cache:
        try:
            out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=3,
                                 cwd=hermes.config.ROOT).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            out = ""
        _cache["commit"] = out
    return _cache["commit"] or None


def model_of(bot: str) -> tuple[str, str]:
    """(model, provider) from the profile config.yaml, mtime-cached to avoid repeated YAML parsing."""
    try:
        cfg = hermes.profile_dir(bot) / "config.yaml"
        cfg_str = str(cfg)
        mtime_ns = cfg.stat().st_mtime_ns
        cached = _MODEL_MTIME_CACHE.get(bot)
        if cached and cached[0] == cfg_str and cached[1] == mtime_ns:
            return cached[2]
        data = YAML(typ="safe").load(cfg.read_text(encoding="utf-8")) or {}
        m = data.get("model")
    except Exception:
        _MODEL_MTIME_CACHE.pop(bot, None)
        return UNKNOWN, UNKNOWN
    if isinstance(m, str):
        res = (m or UNKNOWN, str(data.get("provider") or UNKNOWN))
    elif isinstance(m, dict):
        res = (str(m.get("default") or m.get("name") or UNKNOWN), str(m.get("provider") or UNKNOWN))
    else:
        res = (UNKNOWN, UNKNOWN)
    _MODEL_MTIME_CACHE[bot] = (cfg_str, mtime_ns, res)
    return res


def soul_hash(bot: str) -> str:
    """First 12 hex chars of the sha256 of the profile SOUL.md, mtime-cached."""
    try:
        soul = hermes.profile_dir(bot) / "SOUL.md"
        soul_str = str(soul)
        mtime_ns = soul.stat().st_mtime_ns
        cached = _SOUL_MTIME_CACHE.get(bot)
        if cached and cached[0] == soul_str and cached[1] == mtime_ns:
            return cached[2]
        digest = hashlib.sha256(soul.read_bytes()).hexdigest()[:12]
        _SOUL_MTIME_CACHE[bot] = (soul_str, mtime_ns, digest)
        return digest
    except (OSError, ApiError):
        _SOUL_MTIME_CACHE.pop(bot, None)
        return UNKNOWN


async def toolsets_of(bot: str) -> list[str] | None:
    """Names of the toolsets the bot's API serves as enabled (same source as GET /api/tools). None when unreadable."""
    try:
        r = await hermes.call(bot, "GET", "/v1/toolsets", timeout=5)
        data = r.json()["data"] if r.status_code == 200 else None
        if not isinstance(data, list):
            return None
        return sorted(t["name"] for t in data if t.get("enabled") is True)
    except (ApiError, ValueError, KeyError, TypeError):
        return None


async def snapshot(bot: str, instructions: str | None) -> dict:
    ver, tools, (model, provider), shash, commit = await asyncio.gather(
        hermes_version(),
        toolsets_of(bot),
        asyncio.to_thread(model_of, bot),
        asyncio.to_thread(soul_hash, bot),
        asyncio.to_thread(bff_commit),
    )
    snap = {"hermes_version": ver, "model": model, "provider": provider, "bot_id": bot, "soul_hash": shash,
            "toolsets": tools if tools is not None else UNKNOWN,
            "instructions_mode": "terstruktur" if instructions else "plain"}
    if commit:
        snap["bff_commit"] = commit
    return snap
