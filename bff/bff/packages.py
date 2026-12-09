"""Karyawan-AI employee packages: load the 20 role folders, expose owner-facing views and render profiles.

A package is a folder `templates/karyawan-ai/<Division>/<CODE>_<Role>/` with SOUL.md, AGENTS.md,
USER.md, config.yaml and skills/<name>/SKILL.md. TEMPLATE.md is for human reviewers only and is
never read, installed or served. Loading is cached per process (the folders ship with a release);
call `clear_cache()` after changing them in development.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path

from ruamel.yaml import YAML

from . import config, package_data, package_labels, workspace
from .errors import ApiError

log = logging.getLogger(__name__)

_CODE = re.compile(r"^(?P<code>[A-Z]{2,4}-\d{2})_(?P<slug>[A-Za-z0-9-]+)$")
_VAR = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")
_FIELD_LINE = re.compile(r"^-\s*`?\{\{\s*([A-Za-z0-9_]+)\s*\}\}`?\s*:\s*(.*)$")
_HEADING = re.compile(r"^#{2,4}\s*(.+?)\s*$")
_BOLD_HEADING = re.compile(r"^\*\*(.+?)\*\*\s*$")
_NEUTRAL = "belum diisi"
_ENV_NEUTRAL = "menu sambung akun"
SKILL_CATEGORY = "bawaan"  # folder under the profile skills dir; kept apart from `khusus`

# Tool entries that map onto a Hermes toolset this platform can switch on for the profile.
TOOLSET_FOR_TOOL = {
    "web_search": "web", "web_fetch": "web", "brand_links_reader": "web",
    "website_page_reader": "web", "link_checker": "web", "link_and_render_checker": "web",
    "image_document_reader": "vision", "document_image_reader": "vision",
    "text_to_speech": "tts", "speech_to_text": "stt", "voice_transcription": "stt",
    "design_renderer": "image_gen", "motion_renderer": "video_gen", "video_editor_renderer": "video_gen",
}
# Always on for a BFF chat employee; the field is what the gateway reads per run.
BASE_TOOLSETS = ("web", "vision", "skills", "todo", "memory", "session_search", "connections", "clarify", "tts")

_TIER_VIEW = {"Fast": "fast", "Balanced": "balanced", "Advanced Reasoning": "advanced", "Multimodal": "multimodal"}


@dataclass(frozen=True)
class Skill:
    name: str
    title: str
    description: str
    content: str


@dataclass(frozen=True)
class Package:
    code: str
    folder: Path
    division_folder: str
    division_id: str
    division_name: str
    role_name: str
    title: str
    summary: str
    color: str
    config: dict
    soul: str
    agents: str
    user: str
    skills: tuple[Skill, ...]
    fields: tuple[dict, ...]  # asked role fields: {key,label,help,default}

    def role_defaults(self) -> dict[str, str]:
        """USER.md Bagian 2 defaults (both asked and system sections), raw text."""
        return {f["key"]: f["default"] for f in self.fields}


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def _clean_default(raw: str) -> str:
    value = raw.strip()
    if value.startswith("`") and value.endswith("`") and len(value) > 2:
        value = value[1:-1].strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1].strip()
    if value in {"-", "–", "—", "kosong"} or value.startswith("– "):
        return ""
    return value


def _parse_user_sections(text: str) -> tuple[dict[str, str], dict[str, str]]:
    """Bagian 2 -> (asked, system) key/default pairs. Section wording varies by package, so the
    header decides: "Ditanyakan" asks, "Tidak ditanyakan"/"Diisi sistem"/"Default" are defaults."""
    bag2 = text.split("## Bagian 2", 1)[-1]
    asked: dict[str, str] = {}
    system: dict[str, str] = {}
    section: str | None = None
    for line in bag2.splitlines():
        s = line.strip()
        if not s:
            continue
        heading = None
        m = _HEADING.match(s) or _BOLD_HEADING.match(s)
        if m:
            heading = m.group(1)
        elif s.endswith(":") and not s.startswith("- "):
            heading = s[:-1]
        if heading:
            low = heading.lower()
            if "ditanyakan" in low and "tidak ditanyakan" not in low:
                section = "asked"
            elif any(k in low for k in ("diisi sistem", "tidak ditanyakan", "default", "berdefault")):
                section = "system"
            elif "catatan" in low:
                section = None
            continue
        m = _FIELD_LINE.match(s)
        if not m or section is None:
            continue
        key, value = m.group(1), _clean_default(m.group(2))
        (asked if section == "asked" else system)[key] = value
    return asked, system


def _skill_frontmatter(text: str) -> tuple[str | None, str]:
    """Lenient frontmatter parse: package SKILL.md descriptions may contain ": " (invalid strict YAML)."""
    m = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
    if not m:
        return None, ""
    fm = m.group(1)
    name = None
    nm = re.search(r"^name:\s*([A-Za-z0-9_-]+)\s*$", fm, re.M)
    if nm:
        name = nm.group(1)
    desc = ""
    dm = re.search(r"^description:\s*(.*)$", fm, re.M)
    if dm:
        first = dm.group(1).strip()
        if first in {"|", ">", "|-", ">-", "|+", ">+"}:
            rest = fm[dm.end():].splitlines()
            block = []
            for line in rest:
                if line and not line.startswith((" ", "\t")):
                    break
                block.append(line.strip())
            desc = " ".join(b for b in block if b)
        else:
            desc = first
            if len(desc) >= 2 and desc[0] == desc[-1] and desc[0] in "\"'":
                desc = desc[1:-1]
    desc = " ".join(desc.split())
    if len(desc) > 320:
        desc = desc[:319].rstrip() + "…"
    return name, desc


def _division(folder: str) -> tuple[str, str]:
    known = package_data.DIVISIONS.get(folder)
    if known:
        return known["id"], known["name"]
    slug = re.sub(r"[^a-z0-9]+", "-", folder.lower()).strip("-") or "lainnya"
    return slug, folder.replace("-", " ").title()


def _parse_fields(user_text: str) -> tuple[dict, ...]:
    asked, _system = _parse_user_sections(user_text)
    fields = []
    for key, default in asked.items():
        label, help_ = package_data.ROLE_FIELD_INFO.get(key, (key.replace("_", " ").capitalize(), ""))
        fields.append({"key": key, "label": label, "help": help_, "default": package_data.clean_role_default(default)})
    return tuple(fields)


def _system_defaults(user_text: str) -> dict[str, str]:
    _asked, system = _parse_user_sections(user_text)
    return {key: package_data.clean_role_default(value) for key, value in system.items()}


def _load_skills(folder: Path) -> tuple[Skill, ...]:
    root = folder / "skills"
    out: list[Skill] = []
    if not root.is_dir():
        return ()
    for skill_dir in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")):
        content = _read_text(skill_dir / "SKILL.md")
        if not content:
            continue
        name = skill_dir.name
        fm_name, description = _skill_frontmatter(content)
        if fm_name and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", fm_name):
            name = fm_name
        title = package_data.SKILL_TITLES.get(name) or name.replace("-", " ").capitalize()
        plain = package_data.SKILL_DESCRIPTIONS.get(name) or description
        out.append(Skill(name=name, title=title, description=plain, content=content))
    return tuple(out)


def _load_package(folder: Path) -> Package | None:
    name = folder.name
    m = _CODE.match(name)
    if not m:
        return None
    yaml = YAML(typ="safe")
    try:
        cfg = yaml.load(_read_text(folder / "config.yaml")) or {}
    except Exception:
        log.warning("config.yaml paket %s tidak terbaca; dilewati", folder)
        return None
    if not isinstance(cfg, dict):
        return None
    code = str(cfg.get("role_code") or m.group("code")).strip()
    division_folder = folder.parent.name
    division_id, division_name = _division(division_folder)
    role_info = package_data.ROLES.get(code, {})
    user_text = _read_text(folder / "USER.md")
    return Package(
        code=code, folder=folder, division_folder=division_folder,
        division_id=division_id, division_name=division_name,
        role_name=str(cfg.get("role_name") or m.group("slug").replace("-", " ")),
        title=str(role_info.get("title") or cfg.get("role_name") or code),
        summary=str(role_info.get("summary") or ""),
        color=str(role_info.get("color") or "sky"),
        config=cfg, soul=_read_text(folder / "SOUL.md"), agents=_read_text(folder / "AGENTS.md"),
        user=user_text, skills=_load_skills(folder), fields=_parse_fields(user_text),
    )


_cache: dict[str, tuple[int, dict[str, Package]]] = {}
_sector_cache: list[dict] | None = None
MAPPING_FILE = "industry_mapping.json"


def clear_cache() -> None:
    global _sector_cache
    _cache.clear()
    _sector_cache = None


def _root() -> Path:
    return Path(config.PACKAGES_DIR)


def load_all() -> dict[str, Package]:
    """Every package under the configured root, keyed by role code. Cached; TEMPLATE.md never read."""
    root = _root()
    if not root.is_dir():
        return {}
    try:
        signature = root.stat().st_mtime_ns
    except OSError:
        return {}
    cached = _cache.get(str(root))
    if cached and cached[0] == signature:
        return cached[1]
    packages: dict[str, Package] = {}
    for folder in sorted(root.glob("*/*")):
        if not folder.is_dir() or folder.name.startswith("."):
            continue
        pkg = _load_package(folder)
        if pkg:
            packages[pkg.code] = pkg
    _cache[str(root)] = (signature, packages)
    return packages


def get(code: str) -> Package:
    package = load_all().get(code)
    if not package:
        raise ApiError(404, "Template pegawai tidak ditemukan")
    return package


def exists(code: str | None) -> bool:
    return bool(code) and code in load_all()


# ---------- owner-facing views ----------

def _channels(pkg: Package) -> list[str]:
    channels = pkg.config.get("channels") or {}
    out = []
    for key, value in channels.items():
        if key == "outbound_rules":
            continue
        enabled = value.get("enabled") if isinstance(value, dict) else value
        if enabled is not True:
            continue
        if key == "whatsapp" and pkg.code != "CS-01":
            continue  # WhatsApp is only for the customer service employee
        out.append(key)
    return out


def _schedules(pkg: Package) -> list[dict]:
    out = []
    for tool in pkg.config.get("allowed_tools") or []:
        if not isinstance(tool, dict) or tool.get("name") != "scheduler":
            continue
        for job in tool.get("jobs") or []:
            if not isinstance(job, dict) or job.get("enabled") is False:
                continue
            info = package_data.SCHEDULE_INFO.get(str(job.get("id")), {})
            out.append({
                "id": str(job.get("id") or ""),
                "title": info.get("title") or str(job.get("id") or "").replace("_", " ").capitalize(),
                "when": info.get("when") or str(job.get("schedule") or "Sesuai kebutuhan"),
            })
    return out


def _knowledge(pkg: Package) -> dict:
    return {
        "allowed": [package_labels.knowledge_text(k) for k in pkg.config.get("allowed_kb") or []],
        "denied": [package_labels.knowledge_text(k) for k in pkg.config.get("denied_kb") or []],
    }


def _tools(pkg: Package) -> tuple[list[str], list[str]]:
    supported, unavailable = [], []
    for tool in pkg.config.get("allowed_tools") or []:
        name = str(tool.get("name")) if isinstance(tool, dict) else ""
        info = package_data.TOOL_INFO.get(name)
        if not info:
            if name:
                unavailable.append(name.replace("_", " ").capitalize())
            continue
        label, status, _evidence = info
        if status == "unavailable":
            unavailable.append(label)
        else:
            supported.append(name)
    return supported, unavailable


_VAR_SHORT = {
    "brand_name": "nama usaha", "brand_links": "tautan usaha", "target_audience": "pelanggan utama",
    "tone_preference": "gaya bicara", "jam_operasional": "jam operasional", "kontak_eskalasi": "kontak eskalasi",
    "industry": "bidang usaha", "business_description": "tentang usaha", "bahasa_utama": "bahasa utama",
    "tim_pegawai_ai_aktif": "tim Anda", "kode_instance": "kode pegawai", "cakupan_instance": "seluruh usaha",
}


def _plain_role_default(text: str) -> str:
    """The owner-facing hint for a role field: a `{{var}}` reference becomes the field's name.

    The raw default stays in `pkg.fields`/`role_defaults()` because rendering resolves it against the
    saved profile; this copy is what `/templates` serves, so no UI can print braces at the owner.
    """

    def word(key: str) -> str:
        key = key.strip()
        return _VAR_SHORT.get(key) or key.replace("_", " ")

    if not isinstance(text, str) or "{{" not in text:
        return text or ""
    whole = _VAR.fullmatch(text.strip())
    if whole:
        return f"Otomatis mengikuti {word(whole.group(1))}"
    plain = _VAR.sub(lambda m: word(m.group(1)), text)
    return plain.replace("{{", "").replace("}}", "").replace("`", "").strip()


def _default_name(code: str, taken: frozenset[str]) -> tuple[str, list[str]]:
    """The human name an owner sees prefilled for this role, and the next alternates.

    `taken` holds the names this workspace already uses (lower case). The first free name wins, so a second
    Customer Service hire is offered "Putri" instead of clashing with an existing "Siti".
    """
    primary, alternates = package_data.DEFAULT_NAMES.get(code, ("", ()))
    choices = [primary, *alternates] if primary else []
    free = next((n for n in choices if n.lower() not in taken), choices[0] if choices else "")
    return free, list(alternates)


def template_view(pkg: Package, taken: frozenset[str] = frozenset()) -> dict:
    _supported, unavailable = _tools(pkg)
    default_name, alternates = _default_name(pkg.code, taken)
    return {
        "id": pkg.code, "kind": "package", "code": pkg.code,
        "name": pkg.title, "role": pkg.title, "team": pkg.division_name,
        "color": pkg.color, "description": pkg.summary,
        "division": {"id": pkg.division_id, "name": pkg.division_name},
        "title": pkg.title, "summary": pkg.summary,
        "default_name": default_name,
        "name_alternates": alternates,
        "skills": [{"name": s.name, "title": s.title, "description": s.description} for s in pkg.skills],
        "fields": [{**f, "default": _plain_role_default(f["default"])} for f in pkg.fields],
        "channels": _channels(pkg),
        "schedules": _schedules(pkg),
        "approvals": [package_labels.approval_text(a) for a in pkg.config.get("approval_required_actions") or []],
        "human_only": [package_labels.human_only_text(a) for a in pkg.config.get("restricted_human_only_actions") or []],
        "knowledge": _knowledge(pkg),
        "model_tier": _TIER_VIEW.get(str(pkg.config.get("model_tier")), "balanced"),
        "tools_unavailable": unavailable,
    }


def list_templates(taken: frozenset[str] = frozenset()) -> list[dict]:
    return [template_view(p, taken) for p in load_all().values()]


def builtin_template_view(row: dict, description: str) -> dict:
    """The five builtin employees keep their old shape; package fields are empty."""
    return {"id": row["id"], "kind": "builtin", "name": row["name"], "role": row["role"],
            "team": row["team"], "color": row["color"], "description": description,
            "code": "", "division": None, "title": row["role"], "summary": description,
            "default_name": row["name"], "name_alternates": [], "skills": [],
            "fields": [], "channels": [], "schedules": [], "approvals": [], "human_only": [],
            "knowledge": {"allowed": [], "denied": []}, "model_tier": "", "tools_unavailable": []}


# ---------- business sectors (onboarding) ----------
# The sectors come from the Master Catalog v2.0 file the team keeps on the shared Drive (schema 1.1.0,
# catalog 2.0): 01-12 from the catalog, 13-18 from Kak Khrisna's mapping, 19-22 from an R&D proposal. It
# ships beside the packages and is served through GET /templates, so a new owner's onboarding needs no extra
# request and no second source of truth. Only `sectors` is served; `backlog_sector_ideas` at the top level is
# a private idea list, not an offer, and never reaches the owner.

def _sector_roles(raw, known: dict[str, Package]) -> list[str]:
    """Catalog order, limited to roles this release can actually hire (all 20 today, never a dead row)."""
    return [c for c in raw or [] if isinstance(c, str) and c in known]


def sectors() -> list[dict]:
    """The sectors an owner chooses from, each with its core roles and relevance groups."""
    global _sector_cache
    if _sector_cache is not None:
        return _sector_cache
    path = _root() / MAPPING_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        log.exception("daftar bidang usaha %s tidak terbaca", path)
        raise ApiError(500, "Daftar bidang usaha belum bisa dibaca. Coba lagi sebentar.")
    known = load_all()
    out: list[dict] = []
    for sector in data.get("sectors") or []:
        relevance = sector.get("template_relevance") or {}
        groups = {key: _sector_roles(relevance.get(key), known)
                  for key in ("sangat_relevan", "relevan", "opsional")}
        chosen = _sector_roles(sector.get("onboarding_auto_select_roles"), known)
        if not chosen:  # a catalog drift must not leave the owner with nothing ticked
            chosen = groups["sangat_relevan"][:6]
        if not sector.get("id") or not sector.get("name_id"):
            continue
        out.append({
            "id": str(sector["id"]),
            "name_id": str(sector["name_id"]),
            "example_needs_id": str(sector.get("example_needs_id") or ""),
            "special_boundary_id": str(sector.get("special_boundary_id") or ""),
            "onboarding_auto_select_roles": chosen,
            "template_relevance": groups,
        })
    if not out:
        raise ApiError(500, "Daftar bidang usaha kosong. Coba lagi sebentar.")
    _sector_cache = out
    return out


# ---------- business profile ----------

def business_fields() -> list[dict]:
    return [dict(f) for f in package_data.BUSINESS_FIELDS]


def business_defaults() -> dict[str, str]:
    return {f["key"]: f["default"] for f in package_data.BUSINESS_FIELDS}


def _clean_business_values(values) -> dict[str, str]:
    if values is None:
        return {}
    if not isinstance(values, dict):
        raise ApiError(400, "Nilai Profil Bisnis harus berupa pasangan kunci dan isi")
    known = {f["key"]: f for f in package_data.BUSINESS_FIELDS}
    unknown = sorted(set(values) - set(known))
    if unknown:
        raise ApiError(400, "Kolom tidak dikenal: " + ", ".join(unknown))
    out = {}
    for key, raw in values.items():
        if raw is None:
            out[key] = ""
            continue
        if not isinstance(raw, str):
            raise ApiError(400, f"{known[key]['label']} harus berupa teks")
        value = " ".join(raw.split())
        if len(value) > 500:
            raise ApiError(400, f"{known[key]['label']} maksimal 500 karakter")
        out[key] = value
    return out


def _complete(values: dict[str, str]) -> bool:
    """Only "Nama usaha" blocks a package hire: the rest of the profile may be filled later."""
    return all((values.get(f["key"]) or "").strip() for f in package_data.BUSINESS_FIELDS if f["required"])


async def _owner_email(user_id: str) -> str:
    from . import db

    row = await db.q1("select email from users where id = %s", user_id)
    return ((row or {}).get("email") or "").strip()


async def business_profile(user_id: str) -> dict:
    from . import db

    row = await db.q1("select values from business_profiles where user_id = %s", user_id)
    saved = (row or {}).get("values") or {}
    values = {**business_defaults(), **{k: v for k, v in saved.items() if isinstance(v, str)}}
    # An employee that must reach the owner gets the account email unless the owner named someone else.
    # Read-time only, so the form and every render agree without guessing an empty contact.
    if not (values.get("kontak_eskalasi") or "").strip():
        values["kontak_eskalasi"] = await _owner_email(user_id)
    return {"values": values, "fields": business_fields(), "complete": _complete(values)}


async def save_business_profile(user_id: str, values, role: str | None) -> dict:
    from . import db

    if not workspace.is_admin(role):
        raise ApiError(403, "Hanya pemilik atau admin yang boleh mengubah Profil Bisnis.")
    cleaned = _clean_business_values(values)
    current = await business_profile(user_id)
    merged = {**current["values"], **cleaned}
    missing = [f["label"] for f in package_data.BUSINESS_FIELDS
               if f["required"] and not (merged.get(f["key"]) or "").strip()]
    if missing:
        raise ApiError(400, f"{missing[0]} wajib diisi")
    if cleaned:
        await db.ex(
            "insert into business_profiles (user_id, values) values (%s, %s::jsonb) "
            "on conflict (user_id) do update set values = business_profiles.values || excluded.values, updated_at = now()",
            user_id, json.dumps(cleaned),
        )
    profile = await business_profile(user_id)
    await rerender_package_bots(user_id)
    return profile


async def rerender_package_bots(user_id: str) -> None:
    """Best effort: SOUL.md, AGENTS.md and USER.md of existing package employees follow a profile change. Never fails the save."""
    from . import db, hermes

    try:
        rows = await db.q("select id, template_code, package_values, package_meta from bots "
                          "where user_id = %s and template_code is not null and deleted_at is null", user_id)
    except Exception:
        return
    if not rows:
        return
    profile = await business_profile(user_id)
    for bot in rows:
        try:
            pkg = load_all().get(bot["template_code"])
            if not pkg:
                continue
            pdir = hermes.profile_dir(bot["id"])
            if not (pdir / "USER.md").is_file():
                continue
            values = bot.get("package_values") or {}
            meta = bot.get("package_meta") if isinstance(bot.get("package_meta"), dict) else {}
            instance = meta.get("kode_instance") if isinstance(meta.get("kode_instance"), str) else ""
            if not instance:
                instance = await instance_code_for(user_id, pkg.code, bot["id"])
            rendered = render_package(pkg, profile["values"], values,
                                      system=await system_values(user_id, pkg.code, instance))
            # SOUL.md and AGENTS.md carry business fields too (brand name, contact, tone): a save that only
            # rewrote USER.md left the agent telling customers the old facts.
            for name, text in rendered.items():
                (pdir / name).write_text(text, encoding="utf-8")
        except Exception as e:  # one broken profile must not block the profile save
            log.warning("berkas pegawai %s tidak bisa diperbarui: %r", bot.get("id"), e)


# ---------- rendering ----------

def _system_values(user_id: str, code: str | None = None, instance: str | None = None) -> dict[str, str]:
    """Placeholders the platform fills; `tim_pegawai_ai_aktif` lists the owner's package employees."""
    return {
        "kode_instance": instance or (f"{code}-01" if code else ""),
        "cakupan_instance": "Seluruh usaha",
        "tim_pegawai_ai_aktif": "Belum ada rekan pegawai lain",
    }


async def system_values(user_id: str, code: str, instance: str) -> dict[str, str]:
    from . import db

    rows = await db.q("select template_code from bots where user_id = %s and deleted_at is null and template_code is not null",
                      user_id)
    peers = []
    for row in rows:
        peer = load_all().get(row["template_code"])
        if peer:
            peers.append(f"{peer.code} {peer.title}")
    values = _system_values(user_id, code, instance)
    if peers:
        values["tim_pegawai_ai_aktif"] = "; ".join(sorted(set(peers)))
    return values


def _pool(pkg: Package, business: dict, role: dict, system: dict) -> dict[str, str]:
    pool: dict[str, str] = {**business_defaults()}
    for key, value in (business or {}).items():
        if isinstance(value, str):
            pool[key] = value
    for key, value in _system_defaults(pkg.user).items():
        if isinstance(value, str) and value:
            pool.setdefault(key, value)
    for key, value in pkg.role_defaults().items():
        if isinstance(value, str) and value:
            pool[key] = value
    for key, value in (role or {}).items():
        if isinstance(value, str) and value.strip():
            pool[key] = value
    for key, value in (system or {}).items():
        pool[key] = value
    # Resolve defaults that reference other fields (e.g. pic_gudang -> kontak_eskalasi).
    for _ in range(4):
        changed = False
        for key, value in list(pool.items()):
            if not isinstance(value, str) or "{{" not in value:
                continue
            new = _VAR.sub(lambda m: pool.get(m.group(1).strip(), "") if not m.group(1).strip().startswith("ENV:") else "", value)
            if new != value:
                pool[key] = new
                changed = True
        if not changed:
            break
    return pool


def _render_text(text: str, pool: dict[str, str]) -> str:
    for _ in range(3):
        if "{{" not in text:
            break
        text = _VAR.sub(
            lambda m: (pool.get(m.group(1).strip()) or (_ENV_NEUTRAL if m.group(1).strip().startswith("ENV:") else _NEUTRAL)),
            text,
        )
    return text.replace("{{", "").replace("}}", "")


def render_package(pkg: Package, business: dict, role: dict, *, system: dict | None = None) -> dict[str, str]:
    """SOUL.md, AGENTS.md and USER.md with every placeholder replaced; never a raw {{...}} or secret."""
    pool = _pool(pkg, business, role, system or {})
    return {"SOUL.md": _render_text(pkg.soul, pool),
            "AGENTS.md": _render_text(pkg.agents, pool),
            "USER.md": _render_text(pkg.user, pool)}


def clean_role_values(pkg: Package, raw) -> dict[str, str]:
    """Only the fields the package asks for; unknown keys are ignored (forward compatible)."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ApiError(400, "Nilai pegawai harus berupa pasangan kunci dan isi")
    asked = {f["key"]: f for f in pkg.fields}
    out = {}
    for key, raw_value in raw.items():
        if key not in asked:
            continue
        if raw_value is None:
            continue
        if not isinstance(raw_value, str):
            raise ApiError(400, f"{asked[key]['label']} harus berupa teks")
        value = " ".join(raw_value.split())
        if len(value) > 500:
            raise ApiError(400, f"{asked[key]['label']} maksimal 500 karakter")
        out[key] = value
    return out


# ---------- installation helpers (called by bots.create_bot) ----------

def toolset_union(pkg: Package) -> list[str]:
    out = list(BASE_TOOLSETS)
    for tool in pkg.config.get("allowed_tools") or []:
        name = str(tool.get("name")) if isinstance(tool, dict) else ""
        ts = TOOLSET_FOR_TOOL.get(name)
        if ts and ts not in out:
            out.append(ts)
    return out


def install_skills(slug: str, pkg: Package) -> int:
    """Write package skills under <profile>/skills/bawaan/; DB rows are recorded by `record_skills`."""
    from . import hermes

    root = hermes.profile_dir(slug) / "skills" / SKILL_CATEGORY
    for skill in pkg.skills:
        skill_dir = root / skill.name
        skill_dir.mkdir(parents=True, exist_ok=True)
        (skill_dir / "SKILL.md").write_text(skill.content, encoding="utf-8", newline="\n")
    return len(pkg.skills)


async def record_skills(user_id: str, slug: str, pkg: Package) -> None:
    from . import db

    for skill in pkg.skills:
        await db.ex(
            "insert into skill_files (id, user_id, bot_id, name, description, category, scan, scan_findings, enabled, source, bytes) "
            "values (%s, %s, %s, %s, %s, %s, 'safe', '[]'::jsonb, true, 'builtin', %s) "
            "on conflict (bot_id, name) do update set description = excluded.description, category = excluded.category, "
            "source = 'builtin', enabled = true, bytes = excluded.bytes, updated_at = now()",
            f"{slug}:{skill.name}", user_id, slug, skill.name, skill.description or skill.title,
            SKILL_CATEGORY, len(skill.content.encode("utf-8")),
        )


def apply_toolset_config(slug: str, pkg: Package) -> None:
    """Add the package's supported toolsets to platform_toolsets.api_server before harden runs."""
    from ruamel.yaml import YAML as RtYAML

    from . import hermes

    path = hermes.profile_dir(slug) / "config.yaml"
    if not path.is_file():
        return
    yaml = RtYAML()
    yaml.preserve_quotes = True
    data = yaml.load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        return
    platform = data.get("platform_toolsets")
    if not isinstance(platform, dict):
        platform = {}
        data["platform_toolsets"] = platform
    current = platform.get("api_server")
    current = list(current) if isinstance(current, list) else []
    for ts in toolset_union(pkg):
        if ts not in current:
            current.append(ts)
    platform["api_server"] = current
    with path.open("w", encoding="utf-8") as f:
        yaml.dump(data, f)


def register_privileges(slug: str, pkg: Package, name: str, role: str, team: str) -> None:
    """Map config.yaml mcp_tier onto the bridge's per-agent privilege (defaults to READ otherwise)."""
    from . import mcp_privileges

    tier = str(pkg.config.get("mcp_tier") or "READ").strip().upper()
    if tier not in {"READ", "WRITE", "ADMIN"}:
        tier = "READ"
    try:
        mcp_privileges.register_account(f"acc_{slug}_default", slug, tier, name=name, role=role, team=team)
    except Exception as e:  # never block hiring over the in-memory registry
        log.warning("hak akses %s tidak terdaftar: %r", slug, e)


async def register_existing_privileges() -> None:
    """Startup: the bridge privilege registry is in memory, so package employees re-register every boot."""
    from . import db

    try:
        rows = await db.q("select id, name, role, team, template_code from bots "
                          "where template_code is not null and deleted_at is null")
    except Exception:
        return
    for row in rows:
        pkg = load_all().get(row.get("template_code"))
        if pkg:
            register_privileges(row["id"], pkg, row.get("name") or "", row.get("role") or "", row.get("team") or "")


async def next_instance_code(user_id: str, code: str) -> str:
    from . import db

    row = await db.q1("select count(*)::int as n from bots where user_id = %s and template_code = %s", user_id, code)
    return f"{code}-{(int((row or {}).get('n') or 0) + 1):02d}"


async def instance_code_for(user_id: str, code: str, bot_id: str) -> str:
    """The code a package employee got at hire. Recovered from hire order (deleted rows keep their
    rank, exactly as `next_instance_code` counted them) for bots hired before it was stored."""
    from . import db

    row = await db.q1(
        "select count(*)::int as n from bots b where b.user_id = %s and b.template_code = %s "
        "and (b.created_at, b.id) <= (select created_at, id from bots where id = %s and user_id = %s)",
        user_id, code, bot_id, user_id)
    return f"{code}-{max(1, int((row or {}).get('n') or 1)):02d}"


def package_meta(pkg: Package, role_values: dict) -> dict:
    """What was mapped and what is honestly only recorded, kept on the bot row for the UI/report."""
    supported, unavailable = _tools(pkg)
    channels = _channels(pkg)
    return {
        "model_tier": _TIER_VIEW.get(str(pkg.config.get("model_tier")), "balanced"),
        "channels": channels,
        "channels_mapped": [c for c in channels if c in {"telegram", "web_dashboard", "whatsapp"}],
        "channels_recorded": [c for c in channels if c not in {"telegram", "web_dashboard", "whatsapp"}],
        "approvals": [package_labels.approval_text(a) for a in pkg.config.get("approval_required_actions") or []],
        "human_only": [package_labels.human_only_text(a) for a in pkg.config.get("restricted_human_only_actions") or []],
        "knowledge": _knowledge(pkg),
        "tools_supported": supported,
        "tools_unavailable": unavailable,
        "mcp_tier": str(pkg.config.get("mcp_tier") or "READ"),
        "role_values": role_values,
    }


async def create_default_schedules(user_id: str, slug: str, pkg: Package) -> list[str]:
    """Create the package's concrete recurring jobs through the BFF scheduler. Best effort, never fatal."""
    from . import scheduler

    created = []
    skill_titles = {s.name: s.title for s in pkg.skills}
    for tool in pkg.config.get("allowed_tools") or []:
        if not isinstance(tool, dict) or tool.get("name") != "scheduler":
            continue
        for job in tool.get("jobs") or []:
            if not isinstance(job, dict) or job.get("enabled") is False:
                continue
            info = package_data.SCHEDULE_INFO.get(str(job.get("id")), {})
            days, time = info.get("days"), info.get("time")
            if not days or not time:
                continue
            skill_title = skill_titles.get(str(job.get("skill")), "tugas rutin")
            try:
                await scheduler.create(user_id, {
                    "title": info.get("title") or "Tugas rutin",
                    "prompt": f"Jalankan {skill_title} sesuai jadwal, lalu kirim hasilnya ke pemilik.",
                    "days": list(days), "time": time, "bot_id": slug, "group_id": None,
                })
                created.append(str(job.get("id")))
            except Exception as e:  # a schedule the plan cannot hold must not undo the hiring
                log.warning("jadwal %s untuk %s tidak dibuat: %r", job.get("id"), slug, e)
    return created
