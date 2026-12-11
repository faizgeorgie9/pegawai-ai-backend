"""Bots (stage 4): list, create (Hermes profile + SOUL + key + hardening), edit and delete."""
import asyncio
import json
import logging
import os
import re
import secrets
import shutil
import subprocess
import time
import unicodedata

from . import ai_accounts, auth, config, db, engine, groups, harden, hermes, package_data, packages, settings, subscription, tenancy
from .errors import ApiError

log = logging.getLogger(__name__)

COLORS = {"amber", "teal", "indigo", "sky", "rose", "green", "red", "slate", "plain"}  # same names as the frontend swatches
TEMPLATES = {
    "bimo": "Mengatur alur kerja tim, memecah arahan proyek, dan membagi tugas agar berjalan rapi.",
    "meda": "Meriset tren Gen Z, 3 pilar gaya Colorbox, dan merumuskan pilihan konsep konten.",
    "raka": "Memeriksa detail katalog resmi, panduan ukuran, dan memilih gambar produk yang akurat.",
    "bram": "Menulis naskah per slide, caption Instagram resmi, dan deskripsi gambar untuk keperluan visual.",
    "vina": "Merancang tata letak 5 slide carousel agar rapi di layar HP serta panduan desainnya.",
    "siti": "Membalas pelanggan dengan empatik, jelas, dan sopan.",
    "hendra": "Memimpin tim layanan pelanggan dan memeriksa mutu balasan sebelum dikirim.",
    "rian": "Menulis naskah dan caption yang santai, jujur, dan enak dibaca di HP.",
    "diana": "Menilai mutu naskah dan memberi skor serta catatan perbaikan.",
    "budi": "Merancang arah visual dan menyusun deskripsi aset gambar.",
}
HOUSE_SOUL_PLAIN = """# {name} — {role}, {business}

Kamu {name}, {role} di tim {team} {business}.

## Kepribadian dan peran dari pengguna
{persona}

## Aturan bersama
- Sebut nama usaha pengguna apa adanya: {business}.
- Balasan singkat dan langsung ke inti; di luar naskah panjang, usahakan di bawah 60 kata.
- Di grup, kalau tidak ada yang perlu kamu tambahkan, balas hanya [SILENT], tanpa kata lain.
- Paling banyak 2 putaran revisi, lalu rangkum dalam 3 poin dan serahkan ke @user.
- Jangan mengarang fakta, angka, atau fitur yang tidak disebut di permintaan atau materi usaha pengguna. Bila ragu, tanya satu baris.
- Naskah selalu draf; jangan bilang sudah dipublikasikan atau disetujui.
"""
HOUSE_SOUL = """# {name} — {role}, Colorbox

Kamu {name}, {role} di tim {team} Colorbox (studi kasus brand fashion Colorbox Indonesia untuk proyek Pegawai AI).

## Kepribadian dan peran dari pengguna
{persona}

## Aturan bersama
- Sebut brand "Colorbox".
- Balasan singkat dan langsung ke inti; di luar naskah panjang, usahakan di bawah 60 kata.
- Di grup, kalau tidak ada yang perlu kamu tambahkan, balas hanya [SILENT], tanpa kata lain.
- Paling banyak 2 putaran revisi, lalu rangkum dalam 3 poin dan serahkan ke @user.
- Jangan mengarang fakta, angka, atau fitur yang tidak disebut di permintaan. Bila ragu, tanya satu baris.
- Naskah selalu draf; jangan bilang sudah dipublikasikan atau disetujui.
"""


def _about(b: dict) -> str:
    """Short persona summary for the Info tab: the user's own persona (clipped), else the template's line."""
    text = (b.get("persona") or "").strip() or TEMPLATES.get(b.get("template") or "", "")
    return text if len(text) <= 280 else text[:280].rstrip() + "…"


def view(b: dict) -> dict:
    meta = b.get("package_meta") if isinstance(b.get("package_meta"), dict) else {}
    return {"id": b["id"], "name": b["name"], "role": b["role"], "team": b["team"], "color": b["color"],
            "builtin": b["builtin"], "about": _about(b),
            "model": b.get("model"), "provider": b.get("provider"), "reasoning_effort": b.get("reasoning_effort"), "created_at": b.get("created_at"), "delete_error": b.get("delete_error"),
            "template_code": b.get("template_code"),
            # mapped from the package's config.yaml; WhatsApp only ever true for CS-01.
            # Non-package bots keep the old shape (None) so the frontend's team fallback applies.
            "channels": {"whatsapp": "whatsapp" in (meta.get("channels") or [])} if b.get("template_code") else None,
            **engine.bot_state(b["id"])}


async def list_bots(user_id: str) -> list[dict]:
    """The workspace's AI employees. Archived ones are kept but not working, and the five builtin employees belong
    only to the Colorbox example: neither appears in another workspace's list."""
    rows = await db.q("select * from bots where user_id = %s and deleted_at is null and archived_at is null "
                      "and (%s or not builtin) order by builtin desc, created_at, id",
                      user_id, tenancy.is_colorbox(user_id))
    return [view(b) for b in rows]


async def get_bot(user_id: str, bot_id: str, *, include_archived: bool = False) -> dict:
    """One bot of this workspace. A builtin employee exists only in the Colorbox example (404 elsewhere); an
    archived bot is kept for history but refuses to work (409) unless the caller explicitly reads it."""
    b = await db.q1("select * from bots where id = %s and user_id = %s and deleted_at is null", bot_id, user_id)
    if not b or (b.get("builtin") and not tenancy.is_colorbox(user_id)):
        raise ApiError(404, "Bot tidak ditemukan")
    if b.get("archived_at") and not include_archived:
        raise ApiError(409, engine.ARCHIVED_BOT)
    return b


async def get_bot_view(user_id: str, bot_id: str) -> dict:
    """One bot for the detail and edit pages: the list view plus the full persona text and the template id."""
    b = await get_bot(user_id, bot_id, include_archived=True)
    persona = (b.get("persona") or "").strip() or TEMPLATES.get(b.get("template") or "", "")
    return {**view(b), "persona": persona, "template": b.get("template")}


async def templates(user_id: str) -> dict:
    """Hireable templates and the business sectors onboarding offers, in one payload.

    `templates`: the package employees for every workspace, plus the five builtin employees only in the
    Colorbox example (elsewhere they do not exist). Each package row carries the free default human name.
    `sectors`: every sector in industry_mapping.json (22 today) with its core roles and relevance groups.
    """
    rows = await db.q("select * from bots where builtin order by created_at, id") if tenancy.is_colorbox(user_id) else []
    builtin = [packages.builtin_template_view(r, TEMPLATES.get(r["id"], "")) for r in rows]
    names = await db.q("select name from bots where user_id = %s and deleted_at is null", user_id)
    taken = frozenset(str(r.get("name") or "").strip().lower() for r in names)
    return {"templates": builtin + packages.list_templates(taken), "sectors": packages.sectors()}


async def template_detail(code: str, user_id: str) -> dict:
    """One template: a Karyawan-AI package code, or one of the five builtin employees (Colorbox example only)."""
    if packages.exists(code):
        return packages.template_view(packages.get(code))
    row = await db.q1("select * from bots where builtin and id = %s", code) if tenancy.is_colorbox(user_id) else None
    if not row:
        raise ApiError(404, "Template tidak ditemukan")
    return packages.builtin_template_view(row, TEMPLATES.get(row["id"], ""))


# ---------- create ----------

def _line(v, label: str, required=True) -> str:
    if not isinstance(v, str):
        raise ApiError(400, f"{label} wajib diisi")
    v = " ".join(v.split())  # single line, no control characters
    if required and not v:
        raise ApiError(400, f"{label} wajib diisi")
    if len(v) > 40:
        raise ApiError(400, f"{label} maksimal 40 karakter")
    return v


def make_slug(name: str) -> str:
    ascii_ = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", ascii_.lower())[:24]


async def _free_slug(base: str) -> str:
    n = 1
    while True:
        slug = base if n == 1 else f"{base[:24 - len(str(n))]}{n}"
        taken = await db.q1("select 1 as x from bots where id = %s", slug)
        if not taken and not (config.HERMES_HOME / "profiles" / slug).exists():
            return slug
        n += 1


def _hermes_cli(*args: str, timeout=120) -> None:
    try:
        r = subprocess.run([config.HERMES_BIN, *args], capture_output=True, timeout=timeout, shell=False)
    except (OSError, subprocess.TimeoutExpired):
        raise ApiError(502, "Perintah ke mesin agen gagal atau terlalu lama")
    if r.returncode != 0:
        raise ApiError(502, "Mesin agen menolak perintah (kode %d)" % r.returncode)


def _rewrite_key(slug: str) -> None:
    """Replace only the API_SERVER_KEY line; every other byte stays. The new value is never logged."""
    env = hermes.profile_dir(slug) / ".env"
    lines = env.read_bytes().splitlines(keepends=True) if env.exists() else []
    new = b"API_SERVER_KEY=" + secrets.token_urlsafe(32).encode()
    for i, ln in enumerate(lines):
        if ln.startswith(b"API_SERVER_KEY="):
            lines[i] = new + ln[len(ln.rstrip(b"\r\n")):]
            break
    else:
        if lines and not lines[-1].endswith(b"\n"):
            lines[-1] += b"\r\n"
        lines.append(new + b"\r\n")
    env.write_bytes(b"".join(lines))


def _register_bridge(slug: str) -> None:
    """Point the bridge MCP server header at this profile: a clone keeps the source bot's X-Pegawai-Bot until now."""
    try:
        from . import bridge
        bridge.register_profile(hermes.profile_dir(slug), os.environ.get(bridge.ENV_KEY, ""))
    except Exception as e:  # never fail hiring because the registration cosmetic could not be written
        log.warning("server MCP profil %s tidak terdaftar: %r", slug, e)


def _soul_file(template: str):
    """The persona file of a builtin template: the configured souls dir (repo checkout) first, then the copy
    shipped with the release inside bff/souls, so a server install has the file too. None when neither exists."""
    for base in (config.SOULS_DIR, config.ROOT / "souls"):
        path = base / f"{template}.md"
        if path.is_file():
            return path
    return None


async def _business_name(user_id: str) -> str:
    """The workspace's own name, used in a generated persona instead of the Colorbox example."""
    row = await db.q1("select name from workspaces where tenant_user_id = %s", user_id)
    return ((row or {}).get("name") or "").strip()


def _soul(name: str, role: str, team: str, template: str | None, persona: str | None,
          business: str = "", colorbox: bool = True) -> str:
    if template:
        path = _soul_file(template)
        if path is None:
            # A builtin row from an older install may have no persona file in this release. Hiring it must still
            # work: fall back to the house persona with the template's one-line description.
            log.warning("berkas SOUL template %s tidak ditemukan; memakai persona bawaan", template)
        else:
            src = path.read_text(encoding="utf-8")
            tpl_name = next((b for b in ("Bimo", "Meda", "Raka", "Bram", "Vina", "Siti", "Hendra", "Rian", "Diana", "Budi") if b.lower() == template), template.title())
            body = src.split("\n", 1)[1] if "\n" in src else ""
            body = re.sub(rf"\b{tpl_name}\b", name, body)
            return f"# {name} — {role}, Colorbox\n\nPeran kamu: {role} (tim {team}).\n{body}"
    text = (persona or TEMPLATES.get(template or "", "")).strip() or "Menjalankan perannya sesuai arahan pemilik usaha."
    if not colorbox:
        return HOUSE_SOUL_PLAIN.format(name=name, role=role, team=team, business=business or "usaha Anda", persona=text)
    return HOUSE_SOUL.format(name=name, role=role, team=team, persona=text)


# ---------- Karyawan-AI package employees ----------

CLONE_FROM = {"Customer-Service": "siti"}  # a close builtin profile; harden rewrites the toolset lists anyway


def _model_of(body: dict) -> tuple[str | None, str | None]:
    """The (model, provider) an owner chose for this hire; both or neither, checked by settings' own rules."""
    model, provider = body.get("model"), body.get("provider")
    if not model and not provider:
        return None, None
    if not model or not provider:
        raise ApiError(400, "Model dan provider harus diubah bersama")
    picked = settings.clean_run_fields({"model": model, "provider": provider})
    return picked["model"], picked["provider"]


async def _check_model(plan: dict, user_id: str, model: str | None, provider: str | None) -> None:
    """Refuse a model the plan does not include, and one the provider does not serve, before any profile exists.

    A locked model gets 403 with a plain sentence (no model id, no tier word) so onboarding can show why it is
    disabled. The provider check asks Hermes, which needs a profile to answer from; a workspace hiring its very
    first employee has none, so that answer is deferred to the first run instead of refusing a valid hire.
    """
    if not model:
        return
    try:
        subscription.check_model_tier(plan, model)
    except ApiError as e:
        raise ApiError(403, "Model ini belum termasuk paket Anda. Pilih model lain, atau ajukan naik paket.",
                       upgrade=True) from e
    try:
        await settings.check_model(user_id, model, provider)
    except ApiError as e:
        if e.status == 404:
            return
        raise


async def _capacity(user_id: str) -> dict:
    """Same plan limit as every other hire: counted per workspace, before any profile is created."""
    plan = await engine.get_plan(user_id)
    n = (await db.q1("select count(*)::int as n from bots where user_id = %s and deleted_at is null "
                     "and archived_at is null", user_id))["n"]
    if n >= plan["max_bots"]:
        raise ApiError(402, (f"Pegawai AI di paket {plan['name']} sudah penuh ({n} dari {plan['max_bots']}). "
                             f"Butuh lebih? Hubungi tim Pegawai AI di {config.CONTACT_EMAIL}."),
                       upgrade=True, contact=config.CONTACT_EMAIL, plan=plan["name"], used=n, limit=plan["max_bots"])
    return plan


async def _create_package_bot(user_id: str, body: dict, pkg) -> dict:
    """Hire one package employee: rendered files, installed skills, mapped settings and real JSON evidence."""
    name = _line(body.get("name"), "Nama")
    role = _line(body.get("role") or pkg.title, "Peran")
    team = _line(body.get("team") or pkg.division_name, "Tim")
    color = body.get("color") or pkg.color
    if color not in COLORS:
        raise ApiError(400, "Warna tidak dikenal")
    if body.get("persona"):
        raise ApiError(400, "Pilih salah satu: template atau persona")
    values = packages.clean_role_values(pkg, body.get("values"))
    profile = await packages.business_profile(user_id)
    if not profile["complete"]:
        raise ApiError(409, "Lengkapi Profil Bisnis dulu.")
    base = make_slug(name)
    if not base:
        raise ApiError(400, "Nama harus memuat huruf atau angka")
    model, provider = _model_of(body)
    plan = await _capacity(user_id)
    await _check_model(plan, user_id, model, provider)
    slug = await _free_slug(base)
    instance = await packages.next_instance_code(user_id, pkg.code)
    system = await packages.system_values(user_id, pkg.code, instance)
    rendered = packages.render_package(pkg, profile["values"], values, system=system)
    effort = package_data.MODEL_TIER_EFFORT.get(str(pkg.config.get("model_tier")), "low")
    meta = packages.package_meta(pkg, values)
    meta["kode_instance"] = instance
    try:
        source = CLONE_FROM.get(pkg.division_folder, "rian")
        await asyncio.to_thread(_hermes_cli, "profile", "create", slug, "--clone-from", source, "--no-alias")
        await asyncio.to_thread(_rewrite_key, slug)
        await asyncio.to_thread(_register_bridge, slug)
        await ai_accounts.sync_profile_credentials(user_id, slug)
        pdir = hermes.profile_dir(slug)
        await asyncio.to_thread((pdir / "SOUL.md").write_text, rendered["SOUL.md"], "utf-8")
        await asyncio.to_thread((pdir / "AGENTS.md").write_text, rendered["AGENTS.md"], "utf-8")
        await asyncio.to_thread((pdir / "USER.md").write_text, rendered["USER.md"], "utf-8")
        await asyncio.to_thread(packages.apply_toolset_config, slug, pkg)
        await asyncio.to_thread(harden.harden, slug)
        await asyncio.to_thread(packages.install_skills, slug, pkg)
        await _wait_served(slug)
        left = await asyncio.to_thread(harden.verify, slug, 20)
        if left:
            raise ApiError(502, "Pembatasan alat bot belum aktif")
        row = await db.q1(
            "insert into bots (id, user_id, name, role, team, color, template, persona, builtin, "
            "template_code, package_values, package_meta, reasoning_effort, model, provider) "
            "values (%s, %s, %s, %s, %s, %s, null, %s, false, %s, %s::jsonb, %s::jsonb, %s, %s, %s) returning *",
            slug, user_id, name, role, team, color, pkg.summary or pkg.title, pkg.code,
            json.dumps(values), json.dumps(meta), effort, model, provider,
        )
    except Exception as e:
        await asyncio.to_thread(_cleanup, slug)
        if isinstance(e, ApiError):
            raise
        log.exception("buat pegawai paket %s gagal", slug)  # the 500 below says only "Gagal membuat bot"
        raise ApiError(500, "Gagal membuat bot")
    try:
        await packages.record_skills(user_id, slug, pkg)
    except Exception as e:  # the files are on disk; the list can still read them as builtin
        log.warning("catatan keahlian %s gagal disimpan: %r", slug, e)
    try:
        created = await packages.create_default_schedules(user_id, slug, pkg)
        if created:
            meta["schedules_created"] = created
            await db.ex("update bots set package_meta = %s::jsonb where id = %s", json.dumps(meta), slug)
    except Exception as e:
        log.warning("jadwal bawaan %s tidak dibuat: %r", slug, e)
    packages.register_privileges(slug, pkg, name, role, team)
    auth.invalidate_bot_owner(slug)
    engine.hub.publish("*", "bot_status", {"bot_id": slug, "status": "idle", "activity": None})
    return view(row)


async def create_bot(user_id: str, body: dict) -> dict:
    template, persona = body.get("template"), body.get("persona")
    if packages.exists(template):
        return await _create_package_bot(user_id, body, packages.get(template))
    name, role, team = _line(body.get("name"), "Nama"), _line(body.get("role"), "Peran"), _line(body.get("team"), "Tim")
    color = body.get("color") or "plain"
    if color not in COLORS:
        raise ApiError(400, "Warna tidak dikenal")
    if bool(template) == bool(persona):
        raise ApiError(400, "Pilih salah satu: template atau persona")
    if template and template not in TEMPLATES:
        raise ApiError(400, "Template tidak dikenal")
    if template and not tenancy.is_colorbox(user_id):
        raise ApiError(404, "Template tidak ditemukan")  # the five builtin employees are Colorbox's own
    if persona and (not isinstance(persona, str) or len(persona) > 2000 or not persona.strip()):
        raise ApiError(400, "Persona wajib diisi (maksimal 2000 karakter)")
    base = make_slug(name)
    if not base:
        raise ApiError(400, "Nama harus memuat huruf atau angka")
    model, provider = _model_of(body)
    plan = await engine.get_plan(user_id)
    await _check_model(plan, user_id, model, provider)
    n = (await db.q1("select count(*)::int as n from bots where user_id = %s and deleted_at is null "
                     "and archived_at is null", user_id))["n"]
    if n >= plan["max_bots"]:
        raise ApiError(402, (f"Pegawai AI di paket {plan['name']} sudah penuh ({n} dari {plan['max_bots']}). "
                             f"Butuh lebih? Hubungi tim Pegawai AI di {config.CONTACT_EMAIL}."),
                       upgrade=True, contact=config.CONTACT_EMAIL, plan=plan["name"], used=n, limit=plan["max_bots"])
    slug = await _free_slug(base)
    try:
        await asyncio.to_thread(_hermes_cli, "profile", "create", slug, "--clone-from", template or "rian", "--no-alias")
        await asyncio.to_thread(_rewrite_key, slug)
        await asyncio.to_thread(_register_bridge, slug)
        await ai_accounts.sync_profile_credentials(user_id, slug)
        soul = _soul(name, role, team, template, persona, business=await _business_name(user_id),
                     colorbox=tenancy.is_colorbox(user_id))
        (hermes.profile_dir(slug) / "SOUL.md").write_text(soul, encoding="utf-8")
        await asyncio.to_thread(harden.harden, slug)
        await _wait_served(slug)
        left = await asyncio.to_thread(harden.verify, slug, 20)
        if left:
            raise ApiError(502, "Pembatasan alat bot belum aktif")
        row = await db.q1("insert into bots (id, user_id, name, role, team, color, template, persona, builtin, "
                          "model, provider) values (%s, %s, %s, %s, %s, %s, %s, %s, false, %s, %s) returning *",
                          slug, user_id, name, role, team, color, template, persona, model, provider)
    except Exception as e:
        await asyncio.to_thread(_cleanup, slug)
        if isinstance(e, ApiError):
            raise
        log.exception("buat bot %s gagal", slug)  # the 500 below says only "Gagal membuat bot"
        raise ApiError(500, "Gagal membuat bot")
    auth.invalidate_bot_owner(slug)
    engine.hub.publish("*", "bot_status", {"bot_id": slug, "status": "idle", "activity": None})
    return view(row)


def _cleanup(slug: str) -> None:
    """Best effort removal of a profile whose hire failed. If Hermes refuses (locked state.db), the
    directory is removed directly so a failed hire does not reserve the slug or leave a half profile."""
    try:
        _hermes_cli("profile", "delete", slug, "-y", timeout=60)
        return
    except Exception as e:
        msg = e.message if isinstance(e, ApiError) else repr(e)
        log.warning("profil %s gagal dihapus di Hermes (%s); menghapus foldernya langsung", slug, msg)
    shutil.rmtree(hermes.profile_dir(slug), ignore_errors=True)


async def _wait_served(slug: str) -> float:
    """Wait until the gateway serves the new profile (it rescans every 30 s). Returns seconds waited."""
    start = time.monotonic()
    while time.monotonic() - start < 40:
        try:
            r = await hermes.call(slug, "GET", "/v1/models", timeout=5)
            if r.status_code == 200:
                return time.monotonic() - start
        except ApiError:
            pass
        await asyncio.sleep(2)
    raise ApiError(504, "Agen dibuat tetapi belum siap dipakai. Coba lagi sebentar.")


# ---------- edit ----------

EDITABLE = ("name", "role", "team", "color", "persona", *settings.RUN_FIELDS)


def validate_edit(body: dict, builtin: bool) -> dict:
    """Check a PATCH body and return only the fields to change (same rules as create). Pure: no I/O.
    Builtin bots: their SOUL.md is hand-written and the name/role are inside it, so only the colour and the model fields (database only) may change."""
    unknown = sorted(set(body) - set(EDITABLE))
    if unknown:
        raise ApiError(400, "Kolom tidak dikenal: " + ", ".join(unknown))
    if not body:
        raise ApiError(400, "Tidak ada yang diubah")
    if builtin and set(body) - {"color", *settings.RUN_FIELDS}:
        raise ApiError(403, "Agen sistem hanya bisa diubah warna dan modelnya")
    out: dict = settings.clean_run_fields(body)
    if "name" in body:
        out["name"] = _line(body["name"], "Nama")
        if not make_slug(out["name"]):
            raise ApiError(400, "Nama harus memuat huruf atau angka")
    if "role" in body:
        out["role"] = _line(body["role"], "Peran")
    if "team" in body:
        out["team"] = _line(body["team"], "Tim")
    if "color" in body:
        if body["color"] not in COLORS:
            raise ApiError(400, "Warna tidak dikenal")
        out["color"] = body["color"]
    if "persona" in body:
        p = body["persona"]
        if not isinstance(p, str) or not p.strip() or len(p) > 2000:
            raise ApiError(400, "Persona wajib diisi (maksimal 2000 karakter)")
        out["persona"] = p.strip()
    return out


async def update_bot(user_id: str, bot_id: str, body: dict) -> dict:
    b = await get_bot(user_id, bot_id)
    ch = validate_edit(body, b["builtin"])
    if b.get("template_code") and "persona" in ch:
        # The package employee's SOUL.md is the locked role file; a persona stored here would only change the
        # label in the app while the agent kept its role text. Say so instead of silently dropping it.
        raise ApiError(400, "Pegawai dari paket memakai peran bawaannya. Ubah nama, peran, tim, atau warnanya saja.")
    if "model" in ch:
        if ch["model"]:
            subscription.check_model_tier(await engine.get_plan(user_id), ch["model"])
        await settings.check_model(user_id, ch["model"], ch["provider"], bot_id=bot_id)
    new = {**b, **ch}
    if "persona" in ch:
        new["template"] = None  # a custom persona replaces the template text
    if not b["builtin"] and not b.get("template_code") and set(ch) & {"name", "role", "team", "persona"}:
        try:
            soul = _soul(new["name"], new["role"], new["team"], new["template"], new["persona"],
                         business=await _business_name(user_id), colorbox=tenancy.is_colorbox(user_id))
            await asyncio.to_thread((hermes.profile_dir(bot_id) / "SOUL.md").write_text, soul, "utf-8")
        except OSError:
            raise ApiError(500, "Gagal menyimpan persona bot")
    await db.ex("update bots set name = %s, role = %s, team = %s, color = %s, template = %s, persona = %s, "
                "model = %s, provider = %s, reasoning_effort = %s where id = %s",
                new["name"], new["role"], new["team"], new["color"], new["template"], new["persona"],
                new["model"], new["provider"], new["reasoning_effort"], bot_id)
    if b.get("template_code") and set(ch) & {"name", "role", "team"}:
        pkg = packages.load_all().get(b["template_code"])
        if pkg:  # the MCP privilege directory keeps its own label; follow the edit without a restart
            packages.register_privileges(bot_id, pkg, new["name"], new["role"], new["team"])
    return await get_bot_view(user_id, bot_id)


# ---------- adopt old sessions ----------

_ADOPT_SOURCES = frozenset({"api_server", "telegram"})


async def adopt_bot_sessions(user_id: str, bot_id: str, session_rows: list[dict],
                             created_by: str | None = None) -> list[str]:
    """Ensure Hermes sessions belonging to web chat (`api_server`) or this bot's Telegram adapter (`telegram`)
    are recorded in `chat_sessions` for `user_id` so they appear in web Riwayat. Group sessions stay excluded.
    `created_by` is the person who started the conversation (the workspace owner when unknown)."""
    adopted: list[str] = []
    for s in session_rows:
        sid = s.get("id") if isinstance(s, dict) else None
        src = s.get("source") if isinstance(s, dict) else None
        if isinstance(sid, str) and sid and src in _ADOPT_SOURCES and not sid.startswith("grup-"):
            await db.ex(
                "insert into chat_sessions (session_id, user_id, bot_id, created_by) values (%s, %s, %s, %s) "
                "on conflict do nothing",
                sid, user_id, bot_id, created_by or user_id,
            )
            adopted.append(sid)
    return adopted


async def adopt_sessions() -> None:
    """Startup: register Hermes api_server and telegram sessions made on any active bot so they show in web history.
    Group sessions (grup-*) are excluded. Idempotent. A bot that does not answer is skipped; it is retried next start."""
    for b in await db.q("select id, user_id from bots where deleted_at is null and archived_at is null"):
        try:
            r = await hermes.call(b["id"], "GET", "/api/sessions?limit=200")
            if r.status_code != 200:
                continue
            rows = r.json().get("data", [])
        except (ApiError, ValueError):
            continue
        await adopt_bot_sessions(b["user_id"], b["id"], rows)


# ---------- delete ----------

_BG: set[asyncio.Task] = set()  # strong references: the loop only keeps weak ones to running tasks


async def delete_bot(user_id: str, bot_id: str) -> None:
    """Soft delete: the bot disappears for the user at once; the slow Hermes profile removal (about 10 s) runs in the background.
    A failed removal is logged and puts the bot back with `delete_error`, so the user sees it on the bot and can delete again."""
    b = await get_bot(user_id, bot_id, include_archived=True)
    if b["builtin"]:
        raise ApiError(403, "Agen sistem tidak bisa dihapus")
    busy = await db.q1("select 1 as x from runs where bot_id = %s and status = any(%s) limit 1", bot_id, list(engine.ACTIVE))
    if busy or any(lv.bot == bot_id for lv in engine.LIVE.values()):
        raise ApiError(409, "Bot sedang bekerja. Hentikan tugasnya dulu.")
    await groups.remove_bot_from_groups(bot_id)
    await db.ex("delete from chat_sessions where bot_id = %s", bot_id)
    await db.ex("delete from skill_versions where bot_id = %s", bot_id)
    await db.ex("delete from skill_files where bot_id = %s", bot_id)
    from . import scheduler  # local: scheduler imports bots at module load
    rows = await db.q("select id from schedules where user_id = %s and bot_id = %s "
                      "and kind = 'recurring' and status <> 'cancelled'", user_id, bot_id)
    for row in rows:
        try:
            await scheduler.delete(user_id, str(row["id"]))  # also archives its scheduled tasks
        except ApiError as e:
            log.warning("jadwal %s milik bot %s tidak bisa dibatalkan: %s", row["id"], bot_id, e.message)
    await db.ex("update bots set deleted_at = now(), delete_error = null where id = %s", bot_id)
    auth.invalidate_bot_owner(bot_id)
    settings.invalidate_model_cache(user_id, bot_id)
    # shortcut: if the BFF stops before this task ends, the profile stays on disk (the slug stays reserved); clean it by hand
    t = asyncio.create_task(_remove_profile(bot_id))
    _BG.add(t)
    t.add_done_callback(_BG.discard)


async def _remove_profile(bot_id: str) -> None:
    try:
        await asyncio.to_thread(_hermes_cli, "profile", "delete", bot_id, "-y", timeout=60)
    except Exception as e:  # ApiError from the CLI, or anything unexpected: never let the task die silently
        # The CLI also exits nonzero when the profile is already gone (e.g. a retried delete after the
        # directory was removed): the deletion's goal is reached, so keep the row soft-deleted.
        if not await asyncio.to_thread(hermes.profile_dir(bot_id).exists):
            return
        msg = e.message if isinstance(e, ApiError) else repr(e)
        log.error("profil %s gagal dihapus di Hermes: %s", bot_id, msg)
        await db.ex("update bots set deleted_at = null, delete_error = %s where id = %s",
                    "Profil gagal dihapus di Hermes. Coba hapus lagi.", bot_id)
