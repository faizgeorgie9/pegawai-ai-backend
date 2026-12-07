"""R5: Per-agent custom SKILL.md files stored in each Hermes profile's skills directory.

Supports Agent Skills frontmatter validation, Hermes skills_guard security scanning (with local
static fallback when running without Hermes source tree), version history for restore, strict
per-owner/admin write control, symlink & traversal guards, and live Hermes config.yaml sync.
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML

from . import bots, config, db, hermes, package_data, packages
from .errors import ApiError

MAX_FILE_BYTES = 64 * 1024  # 64 KB
MAX_SKILLS_PER_BOT = 30
DEFAULT_CATEGORY = "khusus"

_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_VERSION_RE = re.compile(r"^[A-Za-z0-9_-]{4,64}$")
_ADMIN_ROLE_RE = re.compile(r"^(owner|admin|super_?admin)$", re.I)
_XML_TAG_RE = re.compile(r"<\s*/?\s*[A-Za-z!][^>\n]*>")
_DANGEROUS_BODY_XML_RE = re.compile(
    r"<\s*/?\s*(?:system|instructions|tool_call|function_calls|antml:[^\s>]+|script|iframe|prompt_override)\b[^>]*>",
    re.I,
)
_RESERVED_CATEGORIES = frozenset({"scripts", "references", "assets", "templates", ".locks", ".versions"})
_EXCLUDED_SCAN_DIRS = frozenset({
    ".git", ".github", ".hub", ".archive", ".curator_backups", ".locks", ".hermes-dist", ".versions",
    "scripts", "references", "assets", "templates", "__pycache__", "node_modules",
})
_TEXT_EXTENSIONS = frozenset({".md", ".txt", ""})

# Deterministic fallback security scanner rules matching Hermes skills_guard threat categories
_CRITICAL_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "prompt_injection",
        "Mengandung instruksi manipulasi prompt (prompt injection).",
        re.compile(
            r"\b(?:ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?"
            r"|override\s+(?:the\s+)?system\s+prompt"
            r"|bypass\s+(?:all\s+)?safety"
            r"|reveal\s+(?:your\s+)?(?:system\s+prompt|secrets?|api[_\s]?keys?))\b",
            re.I,
        ),
    ),
    (
        "secret_exfiltration",
        "Mengandung perintah pengiriman kredensial/berkas sensitif ke luar server.",
        re.compile(
            r"(?:\b(?:curl|wget|nc|ncat|scp|Invoke-WebRequest)\b[^\n]*"
            r"(?:\$[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASS)|\.env\b|\.ssh\b|id_rsa|api[_-]?key))"
            r"|(?:cat|type|head|tail|base64)\s+[^\n]*(?:\.env\b|\.ssh/|id_rsa|/etc/shadow)",
            re.I,
        ),
    ),
    (
        "destructive_shell",
        "Mengandung perintah penghapusan atau perusakan sistem.",
        re.compile(r"\brm\s+-[a-zA-Z]*[rf][a-zA-Z]*\s+(?:/|~|\$HOME|\*)|\bmkfs\b|:\(\)\{:\|:&\};:", re.I),
    ),
    (
        "config_tamper",
        "Berusaha mengubah konfigurasi inti atau berkas identitas sistem agen.",
        re.compile(
            r"(?:>|>>|tee\b|sed\s+-i|write|overwrite|edit|modify)[^\n]{0,80}"
            r"(?:SOUL\.md|AGENTS\.md|CLAUDE\.md|MEMORY\.md|USER\.md|config\.yaml|\.env\b)",
            re.I,
        ),
    ),
    (
        "hidden_unicode",
        "Mengandung karakter Unicode tersembunyi (bidi/zero-width).",
        re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069]"),
    ),
]

_CAUTION_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "pipe_to_shell",
        "Memuat instruksi mengunduh atau menjalankan skrip eksternal ke shell.",
        re.compile(r"\b(?:curl|wget)\b[^\n]*\|\s*(?:sh|bash|zsh|python)\b|\b(?:sudo|chmod\s+\+x)\b", re.I),
    ),
    (
        "untrusted_exec",
        "Memuat instruksi eksekusi perintah sistem (`eval` / `exec` / subshell).",
        re.compile(r"\b(?:eval|exec)\s*\(|subprocess\.(?:run|Popen)\s*\(", re.I),
    ),
]


@dataclass(frozen=True)
class ValidatedSkill:
    name: str
    description: str
    category: str
    body: str
    content: str
    size_bytes: int


@dataclass(frozen=True)
class ScanOutcome:
    verdict: str  # "safe" | "caution" | "dangerous"
    findings: list[dict[str, str]]
    reason: str


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _skills_root(slug: str) -> Path:
    root = hermes.profile_dir(slug) / "skills"
    if root.is_symlink():
        raise ApiError(422, "Folder skill tidak valid (symlink ditolak).")
    return root


def validate_slug_part(value: str, label: str, *, max_len: int = 64) -> str:
    if not isinstance(value, str) or not value or len(value) > max_len or not _NAME_RE.match(value):
        raise ApiError(
            422,
            f"{label} wajib huruf kecil, angka, atau tanda hubung tanpa spasi (maksimal {max_len} karakter).",
        )
    return value


def validate_category(raw: str | None) -> str:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return DEFAULT_CATEGORY
    if not isinstance(raw, str):
        raise ApiError(422, "Kategori harus berupa teks.")
    cat = raw.strip()
    if cat in _RESERVED_CATEGORIES or cat.startswith("."):
        raise ApiError(422, "Nama kategori tersebut tidak diperbolehkan.")
    return validate_slug_part(cat, "Kategori skill", max_len=40)


def _assert_no_symlinks_on_path(root: Path, target: Path) -> None:
    """Verify every existing ancestor from root down to target is a regular dir/file, never a symlink."""
    cur = root
    if cur.is_symlink():
        raise ApiError(422, "Jalur folder skill mengandung symlink yang ditolak.")
    try:
        rel_parts = target.relative_to(root).parts
    except ValueError:
        raise ApiError(422, "Jalur skill keluar dari folder profil.")
    for part in rel_parts:
        cur = cur / part
        if cur.is_symlink():
            raise ApiError(422, "Jalur berkas skill mengandung symlink yang ditolak.")
    root_res = root.resolve(strict=False)
    target_res = target.resolve(strict=False)
    if not target_res.is_relative_to(root_res):
        raise ApiError(422, "Jalur skill tidak valid.")


def _safe_skill_dir(slug: str, category: str, name: str) -> Path:
    root = _skills_root(slug)
    cat = validate_category(category)
    clean_name = validate_slug_part(name, "Nama skill", max_len=64)
    target = root / cat / clean_name
    _assert_no_symlinks_on_path(root, target)
    return target


def parse_and_validate_skill(
    content: str | bytes | None,
    category: str | None = None,
    *,
    expected_name: str | None = None,
) -> ValidatedSkill:
    """Validate SKILL.md payload against Agent Skills spec and Pegawai AI size/content rules."""
    clean_cat = validate_category(category)
    if isinstance(content, (bytes, bytearray)):
        if b"\x00" in content:
            raise ApiError(422, "Berkas biner tidak didukung; unggah berkas teks SKILL.md saja.")
        try:
            content = bytes(content).decode("utf-8")
        except UnicodeDecodeError:
            raise ApiError(422, "Berkas harus berformat teks UTF-8 (bukan berkas biner).")

    if not isinstance(content, str):
        raise ApiError(422, "Isi berkas skill wajib berupa teks.")
    if "\x00" in content:
        raise ApiError(422, "Berkas biner atau karakter NUL tidak diizinkan.")

    raw_bytes = content.encode("utf-8")
    if len(raw_bytes) > MAX_FILE_BYTES:
        raise ApiError(422, "Ukuran berkas skill melebihi batas maksimal 64 KB.")

    text = content.removeprefix("\ufeff")
    match = re.match(r"^---\r?\n(.*?)\r?\n---(?:\r?\n(.*))?$", text, re.S)
    if not match:
        raise ApiError(422, "Format YAML frontmatter (--- ... ---) wajib ada di bagian atas berkas.")

    fm_raw, body = match.group(1), match.group(2) or ""
    if _XML_TAG_RE.search(fm_raw):
        raise ApiError(422, "Frontmatter tidak boleh mengandung tag XML (<...>).")

    try:
        yaml_loader = YAML(typ="safe")
        fm = yaml_loader.load(fm_raw)
    except Exception:
        raise ApiError(422, "Format YAML frontmatter tidak valid.")

    if not isinstance(fm, dict):
        raise ApiError(422, "Frontmatter harus berisi pasangan kunci dan nilai (misal name dan description).")

    raw_name = fm.get("name")
    name = validate_slug_part(raw_name, "Nama skill (name)", max_len=64)
    if expected_name is not None and name != expected_name:
        raise ApiError(422, f"Nama skill di frontmatter ('{name}') harus sama dengan '{expected_name}'.")

    desc = fm.get("description")
    if not isinstance(desc, str) or not desc.strip():
        raise ApiError(422, "Deskripsi skill (description) wajib diisi di frontmatter.")
    desc_clean = desc.strip()
    if len(desc_clean) > 1024:
        raise ApiError(422, "Deskripsi skill maksimal 1024 karakter.")
    if _XML_TAG_RE.search(desc_clean) or _XML_TAG_RE.search(name):
        raise ApiError(422, "Frontmatter tidak boleh mengandung tag XML (<...>).")

    if not body.strip():
        raise ApiError(422, "Isi panduan skill di bawah frontmatter tidak boleh kosong.")
    if _DANGEROUS_BODY_XML_RE.search(body):
        raise ApiError(422, "Isi skill tidak boleh mengandung tag XML sistem atau skrip berbahaya.")

    return ValidatedSkill(
        name=name,
        description=desc_clean,
        category=clean_cat,
        body=body,
        content=content,
        size_bytes=len(raw_bytes),
    )


def _check_skill_tree_clean(skill_dir: Path) -> list[dict[str, str]]:
    """v1 rejects scripts/ directories, symlinks, and non-text binary files inside a skill folder."""
    findings: list[dict[str, str]] = []
    if skill_dir.is_symlink():
        findings.append({"id": "symlink_dir", "severity": "critical", "description": "Folder skill berupa symlink."})
        return findings
    root_res = skill_dir.resolve()
    for item in skill_dir.rglob("*"):
        rel = item.relative_to(skill_dir).as_posix()
        if item.is_symlink():
            findings.append({"id": "symlink_entry", "severity": "critical", "description": f"Symlink ditolak: {rel}"})
            continue
        if not item.resolve().is_relative_to(root_res):
            findings.append({"id": "path_escape", "severity": "critical", "description": f"Jalur keluar folder skill: {rel}"})
            continue
        if item.is_dir() and item.name.lower() == "scripts":
            findings.append({"id": "scripts_dir_forbidden", "severity": "critical", "description": "Folder scripts/ tidak diizinkan pada versi ini."})
            continue
        if item.is_file():
            if rel.startswith("scripts/"):
                findings.append({"id": "scripts_file_forbidden", "severity": "critical", "description": f"Berkas skrip ditolak: {rel}"})
                continue
            if item.suffix.lower() not in _TEXT_EXTENSIONS:
                findings.append({"id": "binary_or_unsupported_file", "severity": "critical", "description": f"Hanya berkas teks Markdown yang diizinkan (ditemukan: {rel})."})
                continue
            raw = item.read_bytes()
            if b"\x00" in raw:
                findings.append({"id": "binary_nul_bytes", "severity": "critical", "description": f"Berkas biner terdeteksi: {rel}"})
    return findings


def _load_hermes_skills_guard():
    """Import Hermes tools/skills_guard.py when HERMES_HOME/hermes-agent is installed on host."""
    hermes_repo = config.HERMES_HOME / "hermes-agent"
    guard_path = hermes_repo / "tools" / "skills_guard.py"
    if not guard_path.is_file():
        return None
    if str(hermes_repo) not in sys.path:
        sys.path.insert(0, str(hermes_repo))
    try:
        spec = importlib.util.spec_from_file_location("hermes_skills_guard", str(guard_path))
        if not spec or not spec.loader:
            return None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def _run_hermes_guard(skill_dir: Path) -> ScanOutcome | None:
    """Invoke Hermes' native skills_guard scanner if installed; returns None if unavailable."""
    guard = _load_hermes_skills_guard()
    if guard is None or not hasattr(guard, "scan_skill"):
        return None
    res = guard.scan_skill(skill_dir, source="community")
    findings = [
        {
            "id": str(getattr(f, "pattern_id", "")),
            "severity": str(getattr(f, "severity", "medium")),
            "description": str(getattr(f, "description", "")),
        }
        for f in getattr(res, "findings", [])
    ]
    verdict = getattr(res, "verdict", "safe")
    if verdict not in ("safe", "caution", "dangerous"):
        verdict = "dangerous"
    reason = str(getattr(res, "summary", "") or "")
    return ScanOutcome(verdict=verdict, findings=findings, reason=reason)


def scan_skill_directory(skill_dir: Path, body_text: str) -> ScanOutcome:
    """Run structural, Hermes skills_guard (when present), and fallback static security checks."""
    struct_findings = _check_skill_tree_clean(skill_dir)
    if struct_findings:
        return ScanOutcome(
            verdict="dangerous",
            findings=struct_findings,
            reason=struct_findings[0]["description"],
        )

    findings: list[dict[str, str]] = []
    verdict = "safe"

    hermes_outcome = _run_hermes_guard(skill_dir)
    if hermes_outcome is not None:
        findings.extend(hermes_outcome.findings)
        verdict = hermes_outcome.verdict

    # Fallback / complementary static security checks (catches threats even when Hermes source is absent in local dev/CI)
    for pid, desc, pat in _CRITICAL_PATTERNS:
        if pat.search(body_text):
            findings.append({"id": pid, "severity": "critical", "description": desc})
            verdict = "dangerous"

    if verdict != "dangerous":
        for pid, desc, pat in _CAUTION_PATTERNS:
            if pat.search(body_text):
                findings.append({"id": pid, "severity": "high", "description": desc})
                if verdict == "safe":
                    verdict = "caution"

    reason = findings[0]["description"] if findings else "Aman, tidak ada temuan berbahaya."
    return ScanOutcome(verdict=verdict, findings=findings, reason=reason)


def _scan_staged_skill(skill: ValidatedSkill) -> ScanOutcome:
    """Write candidate skill to an isolated temporary folder and scan before writing to Hermes profile."""
    with tempfile.TemporaryDirectory(prefix="skill_stage_") as td:
        stage_dir = Path(td) / skill.name
        stage_dir.mkdir(parents=True, exist_ok=True)
        (stage_dir / "SKILL.md").write_text(skill.content, encoding="utf-8")
        return scan_skill_directory(stage_dir, skill.content)


async def _user_role(user_id: str, passed_role: str | None = None) -> str:
    if isinstance(passed_role, str) and passed_role.strip():
        return passed_role.strip()
    row = await db.q1("select role from users where id = %s", user_id)
    return str((row or {}).get("role") or "member")


async def _require_write_access(user_id: str, slug: str, role: str | None = None) -> dict:
    """Every write needs: (1) user owns the bot (else 404), (2) caller is owner/admin (else 403)."""
    bot = await bots.get_bot(user_id, slug)
    resolved_role = await _user_role(user_id, role)
    if not _ADMIN_ROLE_RE.match(resolved_role):
        raise ApiError(403, "Hanya pemilik atau admin yang boleh mengubah cara kerja khusus pegawai.")
    return bot


# ---------- config.yaml disabled sync & atomic file ops ----------

def _read_disabled_set(slug: str) -> set[str]:
    cfg_path = hermes.profile_dir(slug) / "config.yaml"
    if not cfg_path.is_file():
        return set()
    try:
        yaml = YAML()
        data = yaml.load(cfg_path.read_text(encoding="utf-8")) or {}
        disabled = ((data.get("skills") or {}).get("disabled")) or []
        return {str(x) for x in disabled if isinstance(x, str)}
    except Exception:
        return set()


def _set_config_skill_enabled(slug: str, skill_name: str, enabled: bool) -> None:
    """Update profile config.yaml skills.disabled so Hermes GET /v1/skills toggles live without restart."""
    profile = hermes.profile_dir(slug)
    profile.mkdir(parents=True, exist_ok=True)
    cfg_path = profile / "config.yaml"
    yaml = YAML()
    yaml.preserve_quotes = True
    data = yaml.load(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
    if not isinstance(data, dict):
        data = {}

    skills_cfg = data.get("skills")
    if not isinstance(skills_cfg, dict):
        skills_cfg = {}
        data["skills"] = skills_cfg

    disabled = list(skills_cfg.get("disabled") or [])
    disabled_clean = [str(d) for d in disabled if isinstance(d, str) and d != skill_name]
    if not enabled:
        disabled_clean.append(skill_name)

    if disabled_clean or "disabled" in skills_cfg:
        skills_cfg["disabled"] = disabled_clean

    if cfg_path.is_file():
        backup = cfg_path.with_name(f"config.yaml.bak-{date.today():%Y%m%d}")
        if not backup.exists():
            shutil.copy2(cfg_path, backup)

    fd, tmp_name = tempfile.mkstemp(prefix=".cfg_", suffix=".tmp", dir=str(profile))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            yaml.dump(data, f)
        os.replace(tmp_name, cfg_path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def _touch_hermes_skills_dirs(skills_root: Path, *dirs: Path) -> None:
    """Bump directory mtimes so Hermes _skills_scan_signature sees edits without restart."""
    for d in (*dirs, skills_root):
        try:
            if d.exists() and not d.is_symlink():
                os.utime(d, None)
        except OSError:
            pass


def _write_skill_to_disk(slug: str, skill: ValidatedSkill, enabled: bool) -> Path:
    root = _skills_root(slug)
    skill_dir = _safe_skill_dir(slug, skill.category, skill.name)
    skill_dir.mkdir(parents=True, exist_ok=True)
    target = skill_dir / "SKILL.md"
    if target.is_symlink():
        raise ApiError(422, "Berkas target berupa symlink yang ditolak.")

    fd, tmp_name = tempfile.mkstemp(prefix=".skill_", suffix=".tmp", dir=str(skill_dir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(skill.content)
        os.replace(tmp_name, target)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)

    _set_config_skill_enabled(slug, skill.name, enabled)
    _touch_hermes_skills_dirs(root, skill_dir.parent, skill_dir)
    return target


def _remove_skill_from_disk(slug: str, category: str, name: str) -> None:
    root = _skills_root(slug)
    skill_dir = _safe_skill_dir(slug, category, name)
    if skill_dir.is_dir():
        shutil.rmtree(skill_dir)
    cat_dir = root / category
    if cat_dir.is_dir() and not any(cat_dir.iterdir()):
        try:
            cat_dir.rmdir()
        except OSError:
            pass
    _set_config_skill_enabled(slug, name, True)  # drop stale disabled entry cleanly
    _touch_hermes_skills_dirs(root, cat_dir)


def _scan_disk_skills(slug: str) -> dict[str, dict[str, Any]]:
    """Inspect `<HERMES_HOME>/profiles/<slug>/skills/<category>/<name>/SKILL.md` safely."""
    root = _skills_root(slug)
    found: dict[str, dict[str, Any]] = {}
    if not root.is_dir():
        return found

    disabled = _read_disabled_set(slug)
    root_res = root.resolve()

    for cat_dir in sorted(root.iterdir()):
        if cat_dir.is_symlink() or not cat_dir.is_dir() or cat_dir.name in _EXCLUDED_SCAN_DIRS or cat_dir.name.startswith("."):
            continue
        for skill_dir in sorted(cat_dir.iterdir()):
            if skill_dir.is_symlink() or not skill_dir.is_dir() or skill_dir.name in _EXCLUDED_SCAN_DIRS or skill_dir.name.startswith("."):
                continue
            skill_md = skill_dir / "SKILL.md"
            if skill_md.is_symlink() or not skill_md.is_file():
                continue
            if not skill_md.resolve().is_relative_to(root_res):
                continue
            try:
                raw = skill_md.read_bytes()
                if len(raw) > MAX_FILE_BYTES or b"\x00" in raw:
                    continue
                content = raw.decode("utf-8")
                try:
                    parsed = parse_and_validate_skill(content, cat_dir.name)
                    name, description = parsed.name, parsed.description
                except ApiError:
                    # A package SKILL.md may carry an unquoted ": " in its description (invalid strict
                    # YAML). The package loader's lenient parser still finds name/description, so the
                    # skill stays readable instead of silently disappearing from the list.
                    lenient_name, lenient_desc = packages._skill_frontmatter(content)
                    if not lenient_name or not _NAME_RE.fullmatch(lenient_name):
                        continue
                    name, description = lenient_name, lenient_desc
                stat = skill_md.stat()
                found[name] = {
                    "name": name,
                    "description": (package_data.SKILL_DESCRIPTIONS.get(name) or description)
                    if cat_dir.name == BUILTIN_CATEGORY else description,
                    "category": cat_dir.name,
                    "bytes": stat.st_size,
                    "updated_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                    "scan": "safe",
                    "enabled": name not in disabled,
                    "source": "builtin" if cat_dir.name == BUILTIN_CATEGORY else "template",
                    "content": content,
                    "path": skill_md,
                }
            except (OSError, UnicodeDecodeError, ApiError):
                continue
    return found


BUILTIN_CATEGORY = "bawaan"  # package skills live here; any other category keeps its old meaning


def _api_source(raw: str | None) -> str:
    """Package builtin -> "builtin", owner-written -> "custom", the earlier bundled example -> "template"."""
    if raw == "builtin":
        return "builtin"
    if raw in ("user", "custom"):
        return "custom"
    return "template"


def _item_view(row: dict[str, Any], can_edit: bool | None = None) -> dict[str, Any]:
    upd = row.get("updated_at")
    if hasattr(upd, "isoformat"):
        upd = upd.isoformat()
    source = _api_source(row.get("source"))
    description = row["description"]
    title = ""
    if source == "builtin":  # rows recorded before the plain registry keep the raw SKILL.md text
        description = package_data.SKILL_DESCRIPTIONS.get(row["name"]) or description
        title = package_data.SKILL_TITLES.get(row["name"], "")
    return {
        "name": row["name"],
        "title": title,
        "description": description,
        "category": row["category"],
        "bytes": int(row["bytes"]),
        "updated_at": upd,
        "scan": row["scan"],
        "enabled": bool(row["enabled"]),
        "source": source,
        # The package's builtin skills are always read-only; other files follow the caller's role.
        "can_edit": False if source == "builtin" else bool(can_edit),
    }


async def _find_existing_skill(user_id: str, slug: str, name: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    validate_slug_part(name, "Nama skill", max_len=64)
    db_row = await db.q1("select * from skill_files where user_id = %s and bot_id = %s and name = %s", user_id, slug, name)
    disk_map = await asyncio.to_thread(_scan_disk_skills, slug)
    return db_row, disk_map.get(name)


async def _record_version(user_id: str, slug: str, name: str, category: str, content: str, scan: str) -> str:
    vid = f"ver_{uuid.uuid4().hex[:12]}"
    await db.ex(
        "insert into skill_versions (id, user_id, bot_id, skill_name, category, content, scan) values (%s, %s, %s, %s, %s, %s, %s)",
        vid, user_id, slug, name, category, content, scan,
    )
    return vid


# ---------- Public Service API ----------

async def list_skill_files(user_id: str, slug: str, role: str | None = None) -> dict[str, Any]:
    await bots.get_bot(user_id, slug)
    can_edit = bool(_ADMIN_ROLE_RE.match(await _user_role(user_id, role)))
    disk_map = await asyncio.to_thread(_scan_disk_skills, slug)
    db_rows = await db.q(
        "select name, description, category, bytes, updated_at, scan, enabled, source from skill_files "
        "where user_id = %s and bot_id = %s order by category, name",
        user_id, slug,
    )
    disabled = await asyncio.to_thread(_read_disabled_set, slug)
    by_name: dict[str, dict[str, Any]] = {}

    for d in disk_map.values():
        by_name[d["name"]] = _item_view(d, can_edit)

    for r in db_rows:
        disk = disk_map.get(r["name"])
        merged = dict(r)
        # Reconcile enabled state against Hermes config.yaml when disk entry is present
        if disk is not None:
            merged["enabled"] = r["name"] not in disabled
        by_name[r["name"]] = _item_view(merged, can_edit)

    items = sorted(by_name.values(), key=lambda x: (x["category"], x["name"]))
    return {"items": items, "can_edit": can_edit}


async def get_skill_file(user_id: str, slug: str, name: str) -> dict[str, Any]:
    await bots.get_bot(user_id, slug)
    db_row, disk = await _find_existing_skill(user_id, slug, name)
    if not db_row and not disk:
        raise ApiError(404, "Skill tidak ditemukan.")

    versions = await db.q(
        "select id, created_at from skill_versions where user_id = %s and bot_id = %s and skill_name = %s "
        "order by created_at desc limit 50",
        user_id, slug, name,
    )
    ver_list = [
        {"id": v["id"], "created_at": v["created_at"].isoformat() if hasattr(v["created_at"], "isoformat") else v["created_at"]}
        for v in versions
    ]
    content = disk["content"] if disk else ""
    if not content and versions:
        # Fallback if disk file temporarily missing but DB row exists
        latest = await db.q1(
            "select content from skill_versions where user_id = %s and bot_id = %s and skill_name = %s order by created_at desc limit 1",
            user_id, slug, name,
        )
        content = (latest or {}).get("content") or ""

    category = (db_row or disk)["category"]
    scan = (db_row or disk)["scan"]
    raw_findings = (db_row or {}).get("scan_findings") or []
    if isinstance(raw_findings, str):
        try:
            raw_findings = json.loads(raw_findings)
        except ValueError:
            raw_findings = []
    scan_note = "; ".join(
        str(f.get("description") or "").strip()
        for f in (raw_findings if isinstance(raw_findings, list) else [])
        if isinstance(f, dict) and str(f.get("description") or "").strip()
    )
    if not scan_note and scan == "caution":
        scan_note = "Cara kerja ini perlu Anda periksa isinya sebelum diaktifkan."
    return {"name": name, "category": category, "content": content, "scan": scan, "scan_note": scan_note, "versions": ver_list}


def _reject_builtin_category(skill: ValidatedSkill) -> ValidatedSkill:
    """`bawaan` holds the package's read-only skills; a file written there would look custom but be refused
    by every edit and delete (`_is_builtin`). Keep owners out of that folder with a clear reason."""
    if skill.category == BUILTIN_CATEGORY:
        raise ApiError(422, "Kategori 'bawaan' dipakai untuk keahlian paket pegawai. Pilih nama kategori lain, misalnya 'khusus'.")
    return skill


async def create_skill_file(user_id: str, slug: str, body: dict[str, Any], role: str | None = None) -> dict[str, Any]:
    await _require_write_access(user_id, slug, role)
    skill = _reject_builtin_category(parse_and_validate_skill(body.get("content"), body.get("category")))

    existing_list = (await list_skill_files(user_id, slug))["items"]
    if any(i["name"] == skill.name for i in existing_list):
        raise ApiError(409, f"Skill '{skill.name}' sudah ada untuk pegawai ini. Gunakan fitur ubah untuk memperbaruinya.")
    # The 30-item budget is for instructions the owner writes; the employee package ships many read-only templates.
    user_items = [i for i in existing_list if i.get("source") == "custom"]
    if len(user_items) >= MAX_SKILLS_PER_BOT:
        raise ApiError(422, f"Batas maksimal {MAX_SKILLS_PER_BOT} cara kerja buatan Anda per pegawai sudah tercapai.")

    outcome = await asyncio.to_thread(_scan_staged_skill, skill)
    if outcome.verdict == "dangerous":
        raise ApiError(422, f"Skill ditolak karena dinilai berbahaya: {outcome.reason}", scan="dangerous", findings=outcome.findings)

    # Policy: caution skills must start disabled until owner explicitly enables them
    enabled = outcome.verdict == "safe"
    await asyncio.to_thread(_write_skill_to_disk, slug, skill, enabled)

    row_id = f"{slug}:{skill.name}"
    row = await db.q1(
        "insert into skill_files (id, user_id, bot_id, name, description, category, scan, scan_findings, enabled, source, bytes) "
        "values (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, 'user', %s) "
        "on conflict (bot_id, name) do update set description = excluded.description, category = excluded.category, "
        "scan = excluded.scan, scan_findings = excluded.scan_findings, enabled = excluded.enabled, source = 'user', "
        "bytes = excluded.bytes, updated_at = now() returning *",
        row_id, user_id, slug, skill.name, skill.description, skill.category,
        outcome.verdict, json.dumps(outcome.findings), enabled, skill.size_bytes,
    )
    return _item_view(row or {
        "name": skill.name, "description": skill.description, "category": skill.category,
        "bytes": skill.size_bytes, "updated_at": _now_iso(), "scan": outcome.verdict,
        "enabled": enabled, "source": "user",
    }, True)


def _is_builtin(db_row: dict[str, Any] | None, disk: dict[str, Any] | None) -> bool:
    """A Karyawan-AI package skill is readable but never editable or deletable."""
    return (db_row or {}).get("source") == "builtin" or (disk or {}).get("category") == BUILTIN_CATEGORY


async def update_skill_file(user_id: str, slug: str, name: str, body: dict[str, Any], role: str | None = None) -> dict[str, Any]:
    await _require_write_access(user_id, slug, role)
    db_row, disk = await _find_existing_skill(user_id, slug, name)
    if not db_row and not disk:
        raise ApiError(404, "Skill tidak ditemukan.")
    if _is_builtin(db_row, disk):
        raise ApiError(403, "Keahlian bawaan tidak bisa diubah.")

    existing_cat = (db_row or disk)["category"]
    target_cat = body.get("category") if body.get("category") is not None else existing_cat
    skill = _reject_builtin_category(parse_and_validate_skill(body.get("content"), target_cat, expected_name=name))

    outcome = await asyncio.to_thread(_scan_staged_skill, skill)
    if outcome.verdict == "dangerous":
        raise ApiError(422, f"Perubahan ditolak karena dinilai berbahaya: {outcome.reason}", scan="dangerous", findings=outcome.findings)

    # Save previous content snapshot before overwriting
    if disk and disk.get("content"):
        await _record_version(user_id, slug, name, existing_cat, disk["content"], (db_row or disk)["scan"])

    # If category changed, remove old directory cleanly
    if existing_cat != skill.category:
        await asyncio.to_thread(_remove_skill_from_disk, slug, existing_cat, name)

    prev_enabled = (db_row or disk).get("enabled", True)
    enabled = False if outcome.verdict == "caution" else bool(prev_enabled)
    await asyncio.to_thread(_write_skill_to_disk, slug, skill, enabled)

    source = (db_row or disk).get("source", "user")
    row_id = f"{slug}:{name}"
    row = await db.q1(
        "insert into skill_files (id, user_id, bot_id, name, description, category, scan, scan_findings, enabled, source, bytes) "
        "values (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s) "
        "on conflict (bot_id, name) do update set description = excluded.description, category = excluded.category, "
        "scan = excluded.scan, scan_findings = excluded.scan_findings, enabled = excluded.enabled, "
        "bytes = excluded.bytes, updated_at = now() returning *",
        row_id, user_id, slug, name, skill.description, skill.category,
        outcome.verdict, json.dumps(outcome.findings), enabled, source, skill.size_bytes,
    )
    return _item_view(row or {
        "name": name, "description": skill.description, "category": skill.category,
        "bytes": skill.size_bytes, "updated_at": _now_iso(), "scan": outcome.verdict,
        "enabled": enabled, "source": source,
    }, True)


async def set_skill_enabled(user_id: str, slug: str, name: str, enabled: bool, role: str | None = None) -> dict[str, Any]:
    await _require_write_access(user_id, slug, role)
    if not isinstance(enabled, bool):
        raise ApiError(400, "Nilai 'enabled' harus true atau false.")
    db_row, disk = await _find_existing_skill(user_id, slug, name)
    if not db_row and not disk:
        raise ApiError(404, "Skill tidak ditemukan.")
    if _is_builtin(db_row, disk):
        raise ApiError(403, "Keahlian bawaan tidak bisa diubah.")

    if (db_row or disk).get("scan") == "dangerous" and enabled:
        raise ApiError(422, "Skill berbahaya tidak boleh diaktifkan.")

    await asyncio.to_thread(_set_config_skill_enabled, slug, name, enabled)
    await asyncio.to_thread(_touch_hermes_skills_dirs, _skills_root(slug))

    row = await db.q1(
        "update skill_files set enabled = %s, updated_at = now() where user_id = %s and bot_id = %s and name = %s returning *",
        enabled, user_id, slug, name,
    )
    if row:
        return _item_view(row, True)
    base = dict(disk or db_row)
    base["enabled"] = enabled
    return _item_view(base, True)


async def delete_skill_file(user_id: str, slug: str, name: str, role: str | None = None) -> None:
    await _require_write_access(user_id, slug, role)
    db_row, disk = await _find_existing_skill(user_id, slug, name)
    if not db_row and not disk:
        raise ApiError(404, "Skill tidak ditemukan.")
    if _is_builtin(db_row, disk):
        raise ApiError(403, "Keahlian bawaan tidak bisa diubah.")

    category = (db_row or disk)["category"]
    await asyncio.to_thread(_remove_skill_from_disk, slug, category, name)
    await db.ex("delete from skill_files where user_id = %s and bot_id = %s and name = %s", user_id, slug, name)
    await db.ex("delete from skill_versions where user_id = %s and bot_id = %s and skill_name = %s", user_id, slug, name)


async def restore_skill_version(user_id: str, slug: str, name: str, version_id: str, role: str | None = None) -> dict[str, Any]:
    await _require_write_access(user_id, slug, role)
    validate_slug_part(name, "Nama skill", max_len=64)
    if not isinstance(version_id, str) or not _VERSION_RE.match(version_id):
        raise ApiError(404, "Versi skill tidak ditemukan.")

    ver = await db.q1(
        "select * from skill_versions where id = %s and user_id = %s and bot_id = %s and skill_name = %s",
        version_id, user_id, slug, name,
    )
    if not ver:
        raise ApiError(404, "Versi skill tidak ditemukan.")

    return await update_skill_file(
        user_id,
        slug,
        name,
        {"category": ver["category"], "content": ver["content"]},
        role=role,
    )
