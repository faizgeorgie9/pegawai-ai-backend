"""Hardening for bots served over the API (section 8).

Usage: uv run python -m bff.harden [--profile X]   (default: the five builtin bots)

Removes terminal, file, code_execution, browser, computer_use, cronjob and delegation (no scheduled jobs or
sub-agents that keep working after a stop) from platform_toolsets.api_server AND platform_toolsets.cli (Kanban
workers run on the cli platform, gateway/session_kanban.py:69), adds `clarify` to api_server (the model may ask
the user a question; the BFF forwards it as an input card) and sets approvals.mode: manual in the profile
config.yaml. When cli is not set yet it starts from `hermes -p <bot> tools list --platform cli`.
Idempotent; config.yaml is backed up before the first change.
Only the API server and the cli platform are affected: Hermes Desktop Bot Mode uses other platforms and keeps its tools.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import date

import httpx
from ruamel.yaml import YAML

from . import bridge, config, hermes

# mobile_device: phone contacts, location, health and calendar tools that Hermes 1.0's default
# hermes-mobile-app-connector plugin switches on for every profile, outside platform_toolsets.
DENY = {"terminal", "file", "code_execution", "browser", "computer_use", "cronjob", "delegation", "mobile_device"}
ALLOW = {"clarify"}  # added to api_server when missing
# Default plugins Hermes 1.0 installs into every profile that no employee uses: the phone connector (see DENY)
# and two chat platforms (QQ, WeChat). Kept disabled so they load nothing and expose nothing.
DISABLED_PLUGINS = ("hermes-mobile-app-connector", "qqbot", "weixin")
DEFAULT_TTS_PROVIDER = "edge"
BUILTIN = ["bimo", "meda", "raka", "bram", "vina", "siti", "hendra", "rian", "diana", "budi"]


def _toolsets_from_gateway(slug: str) -> list[dict]:
    r = httpx.get(f"{config.HERMES_API_URL}/p/{slug}/v1/toolsets",
                  headers={"Authorization": f"Bearer {hermes.bot_key(slug)}"}, timeout=10)
    r.raise_for_status()
    return r.json()["data"]


def enabled_toolsets(slug: str) -> list[str]:
    return [t["name"] for t in _toolsets_from_gateway(slug) if t["enabled"]]


def cli_enabled_toolsets(slug: str) -> list[str]:
    """Toolsets enabled on the cli platform now (`hermes tools list` prints '<mark> enabled  <name>' per toolset)."""
    exe = shutil.which("hermes") or "hermes"
    out = subprocess.run([exe, "-p", slug, "tools", "list", "--platform", "cli"], capture_output=True, timeout=60,
                         env={**os.environ, "PYTHONIOENCODING": "utf-8"}, check=True).stdout.decode("utf-8", "replace")
    return [m.group(1) for line in out.splitlines() if (m := re.match(r"\s*\S+\s+enabled\s+(\S+)", line))]


_TG_START_HOOK_YAML = (
    "name: telegram-start\n"
    "description: Reply to Telegram /start with a friendly employee greeting\n"
    "events:\n"
    "  - \"command:start\"\n"
)

_TG_START_HOOK_HANDLER = '''"""Greet Telegram users when they tap Start (/start) instead of dropping the ping silently."""
from pathlib import Path
from typing import Any, Optional

_PROFILE = Path(__file__).resolve().parents[2]


def _employee_name() -> str:
    soul = _PROFILE / "SOUL.md"
    if soul.is_file():
        for ln in soul.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = ln.strip()
            if s.startswith("# "):
                raw = s[2:].split("\\u2014", 1)[0].split(" - ", 1)[0].strip()
                if raw:
                    return raw
    return _PROFILE.name.replace("_", " ").replace("-", " ").title()


def handle(event_type: str, context: Optional[dict[str, Any]] = None) -> Optional[dict[str, Any]]:
    if (context or {}).get("platform") != "telegram":
        return None
    name = _employee_name()
    return {
        "decision": "handled",
        "message": (
            f"Halo! Saya {name}, asisten AI Anda di Telegram.\\n\\n"
            "Silakan langsung ketik pesan atau pertanyaan Anda di sini."
        ),
    }
'''


def ensure_telegram_start_hook(slug: str) -> bool:
    """Install the per-profile Hermes hook that greets users on `/start` over Telegram."""
    try:
        pdir = hermes.profile_dir(slug)
    except Exception:
        return False
    if not pdir.is_dir():
        return False
    hook_dir = pdir / "hooks" / "telegram-start"
    hook_dir.mkdir(parents=True, exist_ok=True)
    changed = False
    for fname, body in (("HOOK.yaml", _TG_START_HOOK_YAML), ("handler.py", _TG_START_HOOK_HANDLER)):
        target = hook_dir / fname
        if not target.exists() or target.read_text(encoding="utf-8", errors="ignore") != body:
            target.write_text(body, encoding="utf-8")
            changed = True
    return changed


def harden(slug: str) -> bool:
    """Edit the profile config.yaml. Returns True when the file changed."""
    path = hermes.profile_dir(slug) / "config.yaml"
    yaml = YAML()  # round-trip: keeps other keys and comments
    yaml.preserve_quotes = True
    data = yaml.load(path.read_text(encoding="utf-8")) or {}
    current = (data.get("platform_toolsets") or {}).get("api_server")
    if not isinstance(current, list):
        current = enabled_toolsets(slug)  # not set yet: start from what the API serves now
    wanted = [t for t in current if t not in DENY] + [t for t in sorted(ALLOW) if t not in current]
    changed = False
    if data.get("platform_toolsets") is None:
        data["platform_toolsets"] = {}
        changed = True
    if list(data["platform_toolsets"].get("api_server") or []) != wanted or "api_server" not in data["platform_toolsets"]:
        data["platform_toolsets"]["api_server"] = wanted
        changed = True
    changed |= bridge._toolset_for(data)  # keep the `pegawai` MCP server selectable when api_server names MCP servers
    cli = data["platform_toolsets"].get("cli")
    # Not set yet, or set to a bundle such as `hermes-cli` (which switches on terminal, file, browser, ...): start from
    # what the cli platform really has, so the denied toolsets inside the bundle can be removed one by one.
    if not isinstance(cli, list) or any(str(t).startswith("hermes-") for t in cli):
        cli = cli_enabled_toolsets(slug)
    cli_wanted = [t for t in cli if t not in DENY]
    if list(data["platform_toolsets"].get("cli") or []) != cli_wanted or "cli" not in data["platform_toolsets"]:
        data["platform_toolsets"]["cli"] = cli_wanted
        changed = True
    tg = data["platform_toolsets"].get("telegram")
    if isinstance(tg, list) and (tg == ["hermes-telegram"] or any(t in DENY for t in tg)):
        data["platform_toolsets"]["telegram"] = list(wanted)
        changed = True
    if data.get("approvals") is None:
        data["approvals"] = {}
        changed = True
    if data["approvals"].get("mode") != "manual":
        data["approvals"]["mode"] = "manual"
        changed = True
    tts_cfg = data.get("tts")
    if not isinstance(tts_cfg, dict):
        data["tts"] = {"provider": DEFAULT_TTS_PROVIDER}
        changed = True
    elif not str(tts_cfg.get("provider") or "").strip():
        tts_cfg["provider"] = DEFAULT_TTS_PROVIDER
        changed = True
    changed |= _disable_plugins(data)
    if changed:
        backup = path.with_name(f"config.yaml.bak-{date.today():%Y%m%d}")
        if not backup.exists():
            shutil.copy2(path, backup)
        with path.open("w", encoding="utf-8") as f:
            yaml.dump(data, f)
    ensure_telegram_start_hook(slug)
    return changed


def _disable_plugins(data) -> bool:
    """Move DISABLED_PLUGINS from plugins.enabled to plugins.disabled. Returns True when `data` changed."""
    plugins = data.get("plugins")
    if not isinstance(plugins, dict):
        return False  # no plugin section: Hermes has installed no default plugins into this profile
    enabled = list(plugins.get("enabled") or [])
    disabled = list(plugins.get("disabled") or [])
    keep = [p for p in enabled if p not in DISABLED_PLUGINS]
    add = [p for p in DISABLED_PLUGINS if p not in disabled]
    if keep == enabled and not add:
        return False
    plugins["enabled"] = keep
    plugins["disabled"] = disabled + add
    return True


def harden_telegram(slug: str) -> bool:
    """Restrict `platform_toolsets.telegram` on a profile and ensure manual approvals before enabling a per-agent Telegram bot."""
    path = hermes.profile_dir(slug) / "config.yaml"
    if not path.is_file():
        return False
    yaml = YAML()
    yaml.preserve_quotes = True
    data = yaml.load(path.read_text(encoding="utf-8")) or {}
    pt = data.get("platform_toolsets")
    if not isinstance(pt, dict):
        pt = {}
        data["platform_toolsets"] = pt
    api_cur = pt.get("api_server")
    base = [t for t in api_cur if isinstance(t, str) and t not in DENY] if isinstance(api_cur, list) else []
    for a in sorted(ALLOW):
        if a not in base:
            base.append(a)
    if not base:
        base = ["web", "vision", "skills", "memory", "session_search", "clarify"]
    changed = False
    if list(pt.get("telegram") or []) != base:
        pt["telegram"] = list(base)
        changed = True
    approvals = data.get("approvals")
    if not isinstance(approvals, dict):
        approvals = {}
        data["approvals"] = approvals
        changed = True
    if approvals.get("mode") != "manual":
        approvals["mode"] = "manual"
        changed = True
    if changed:
        backup = path.with_name(f"config.yaml.bak-{date.today():%Y%m%d}")
        if not backup.exists():
            shutil.copy2(path, backup)
        with path.open("w", encoding="utf-8") as f:
            yaml.dump(data, f)
    ensure_telegram_start_hook(slug)
    return changed


def verify(slug: str, wait: int = 0) -> list[str]:
    """Names of denied toolsets still enabled on api_server or cli (empty list = hardened). Polls up to `wait` seconds."""
    end = time.monotonic() + wait
    while True:
        left = sorted((set(enabled_toolsets(slug)) | set(cli_enabled_toolsets(slug))) & DENY)
        if not left or time.monotonic() >= end:
            return left
        time.sleep(2)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", help="harden only this profile")
    args = ap.parse_args()
    bad = 0
    for slug in [args.profile] if args.profile else BUILTIN:
        changed = harden(slug)
        left = verify(slug, wait=0 if not changed else 10)
        print(f"{slug}: {'diubah' if changed else 'sudah aman'}"
              + (f", MASIH AKTIF: {', '.join(left)} (jalankan: hermes gateway restart)" if left else ", terminal dan sejenisnya nonaktif, clarify aktif"))
        bad += bool(left)
    print("Catatan: hanya API server dan platform cli (Kanban) yang dibatasi. Hermes Desktop Bot Mode memakai platform lain dan tidak terpengaruh.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
