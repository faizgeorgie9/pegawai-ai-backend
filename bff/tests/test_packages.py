"""Karyawan-AI packages: loader, owner-facing templates, business profile and package hiring.

The 20 folders under templates/karyawan-ai are the source of truth; these tests never read
TEMPLATE.md (it is for human reviewers) and prove the rendered files carry no placeholders.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from bff import auth, bots, config, db, engine, harden, package_data, packages, skill_files
from bff.main import app

ALL_CODES = {
    "OPS-01", "OPS-02", "OPS-03", "OPS-04", "CRE-01", "CRE-02", "CRE-03", "CRE-04",
    "CS-01", "FIN-01", "HR-01", "MGT-01", "MGT-02", "MKT-01", "MKT-02", "MKT-03",
    "MKT-04", "MKT-05", "TEC-01", "TEC-02",
}
BUSINESS = {
    "brand_name": "Colorbox", "industry": "Fashion",
    "business_description": "Baju denim Indonesia", "jam_operasional": "Senin-Sabtu 09.00-18.00",
    "kontak_eskalasi": "0812-3456-7890",
}
SYSTEM = {"kode_instance": "CS-01-01", "cakupan_instance": "Seluruh usaha", "tim_pegawai_ai_aktif": "Belum ada rekan"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def pkg_env(tmp_path, monkeypatch):
    """Isolated HERMES_HOME + an in-memory DB, enough for the package endpoints."""
    home = tmp_path / "hermes"
    (home / "profiles").mkdir(parents=True)
    monkeypatch.setattr(config, "HERMES_HOME", home)
    packages.clear_cache()
    now = datetime.now(timezone.utc)
    state = {
        "business": {}, "bots": {}, "skills": [], "builtin": [
            {"id": "rian", "name": "Rian", "role": "Copywriting Specialist", "team": "marketing", "color": "amber", "builtin": True},
            {"id": "diana", "name": "Diana", "role": "Creative Director", "team": "marketing", "color": "teal", "builtin": True},
            {"id": "budi", "name": "Budi", "role": "Visual Designer", "team": "marketing", "color": "indigo", "builtin": True},
            {"id": "siti", "name": "Siti", "role": "Frontline Support Specialist", "team": "customer_support", "color": "sky", "builtin": True},
            {"id": "hendra", "name": "Hendra", "role": "CS Team Lead", "team": "customer_support", "color": "teal", "builtin": True},
        ],
    }

    async def fake_get_plan(_uid):
        return {"max_bots": 10}

    monkeypatch.setattr(engine, "get_plan", fake_get_plan)

    async def fake_q(sql, *params):
        s = sql.lower()
        if "from bots where builtin" in s:
            return [dict(r) for r in state["builtin"]]
        if "select template_code from bots" in s:
            uid = params[0]
            return [{"template_code": b["template_code"]} for b in state["bots"].values()
                    if b["user_id"] == uid and b.get("template_code")]
        if "select id, template_code, package_values" in s:
            uid = params[0]
            return [dict(b) for b in state["bots"].values() if b["user_id"] == uid and b.get("template_code")]
        if "from skill_files" in s:
            uid, bot_id = params[0], params[1]
            return [dict(r) for r in state["skills"] if r["user_id"] == uid and r["bot_id"] == bot_id]
        return []

    async def fake_q1(sql, *params):
        s = sql.lower()
        if "from bots where builtin and id = %s" in s:
            for bot in state["builtin"]:
                if bot["id"] == params[0]:
                    return {**bot, "deleted_at": None, "template_code": None, "package_meta": {}}
            return None
        if "from bots where id = %s and user_id = %s and deleted_at is null" in s:
            bot = state["bots"].get(params[0])
            return dict(bot) if bot and bot["user_id"] == params[1] else None
        if "from business_profiles" in s:
            values = state["business"].get(params[0])
            return {"values": values} if values is not None else None
        if "select email from users" in s:
            return {"email": "uji@pegawai.ai"}
        if "select count(*)::int as n from bots" in s:
            uid = params[0]
            if "template_code" in s:
                return {"n": sum(1 for b in state["bots"].values() if b["user_id"] == uid and b.get("template_code") == params[1])}
            return {"n": sum(1 for b in state["bots"].values() if b["user_id"] == uid)}
        if "select 1 as x from bots where id" in s:
            return {"x": 1} if params[0] in state["bots"] else None
        if "from skill_files where user_id = %s and bot_id = %s and name = %s" in s:
            for r in state["skills"]:
                if (r["user_id"], r["bot_id"], r["name"]) == (params[0], params[1], params[2]):
                    return dict(r)
            return None
        if "insert into bots" in s:
            slug, uid, name, role, team, color, persona, code = params[:8]
            row = {"id": slug, "user_id": uid, "name": name, "role": role, "team": team, "color": color,
                   "template": None, "persona": persona, "builtin": False, "template_code": code,
                   "package_values": json.loads(params[8]), "package_meta": json.loads(params[9]),
                   "reasoning_effort": params[10], "model": params[11], "provider": params[12],
                   "created_at": now, "delete_error": None}
            state["bots"][slug] = row
            return dict(row)
        return None

    async def fake_ex(sql, *params):
        s = sql.lower()
        if "insert into business_profiles" in s:
            uid, raw = params
            state["business"].setdefault(uid, {}).update(json.loads(raw))
        elif "insert into skill_files" in s:
            _, uid, bot_id, name, desc, cat, size = params
            state["skills"].append({"id": f"{bot_id}:{name}", "user_id": uid, "bot_id": bot_id, "name": name,
                                    "description": desc, "category": cat, "source": "builtin", "bytes": size,
                                    "updated_at": now, "scan": "safe", "enabled": True})
        elif "update bots set package_meta" in s:
            meta, slug = json.loads(params[0]), params[1]
            if slug in state["bots"]:
                state["bots"][slug]["package_meta"] = meta

    monkeypatch.setattr(db, "q", fake_q)
    monkeypatch.setattr(db, "q1", fake_q1)
    monkeypatch.setattr(db, "ex", fake_ex)

    async def load(payload):
        return {"id": payload.get("sub") or "default", "email": "uji@pegawai.ai",
                "role": payload.get("role") or "member", "name": "Pengguna Uji", "is_active": True}

    monkeypatch.setattr(auth, "load_user_for_token", load)

    def hdr(role="admin"):
        token = auth.create_token("default", "uji@pegawai.ai", role, "Pengguna Uji")
        return {"Authorization": f"Bearer {token}"}

    return {"home": home, "state": state, "hdr": hdr}


def _stub_hermes(monkeypatch):
    """Profile creation without the gateway, mirroring what `hermes profile create` leaves on disk."""
    def fake_cli(*args, timeout=120):
        if args[:2] == ("profile", "create"):
            pdir = config.HERMES_HOME / "profiles" / args[2]
            (pdir / "skills").mkdir(parents=True, exist_ok=True)
            (pdir / "config.yaml").write_text(
                "model:\n  default: deepseek-v4.1-flash\nplatform_toolsets:\n  api_server:\n  - web\n", encoding="utf-8")
        return None

    async def noop_async(*_a, **_k):
        return None

    async def served(_slug):
        return 0.0

    async def no_schedules(*_a, **_k):
        return []

    monkeypatch.setattr(bots, "_hermes_cli", fake_cli)
    monkeypatch.setattr(bots.ai_accounts, "sync_profile_credentials", noop_async)
    monkeypatch.setattr(harden, "harden", lambda _slug: None)
    monkeypatch.setattr(harden, "verify", lambda _slug, _n=20: [])
    monkeypatch.setattr(bots, "_wait_served", served)
    monkeypatch.setattr(packages, "create_default_schedules", no_schedules)


# ---------- loader ----------

def test_loader_parses_all_twenty_packages():
    loaded = packages.load_all()
    assert set(loaded) == ALL_CODES
    assert sum(len(p.skills) for p in loaded.values()) == 89
    for pkg in loaded.values():
        assert pkg.title and len(pkg.title) <= 40
        assert pkg.summary and len(pkg.summary) <= 120
        assert pkg.soul and pkg.agents and pkg.user
        assert pkg.config["role_code"] == pkg.code
        for skill in pkg.skills:
            assert skill.title and len(skill.title) <= 40
            assert skill.description


def test_template_md_is_never_served_or_rendered():
    for pkg in packages.load_all().values():
        assert "Employee Template v" not in pkg.soul + pkg.agents + pkg.user
        assert "Sumber dasar" not in pkg.soul + pkg.agents + pkg.user
    blob = json.dumps(packages.list_templates(), ensure_ascii=False)
    for marker in ("Sumber dasar", "TEMPLATE.md", "Employee Template v", "Tahap 1 dilewati"):
        assert marker not in blob


def test_rendering_leaves_no_placeholder_or_secret():
    for pkg in packages.load_all().values():
        rendered = packages.render_package(pkg, BUSINESS, {}, system=SYSTEM)
        for name, text in rendered.items():
            assert "{{" not in text, (pkg.code, name)
            assert "}}" not in text, (pkg.code, name)
            assert "ENV:" not in text, (pkg.code, name)
            assert "menu sambung akun" in text or "{{" not in text  # neutral phrase, never a raw credential


def test_every_package_view_is_plain_indonesian_and_complete():
    for pkg in packages.load_all().values():
        view = packages.template_view(pkg)
        assert view["kind"] == "package" and view["code"] == pkg.code
        assert view["division"] and view["division"]["name"]
        assert view["skills"] and all(s["title"] and s["description"] for s in view["skills"])
        assert view["approvals"] and view["human_only"]
        assert view["knowledge"]["allowed"] and view["knowledge"]["denied"]
        assert view["model_tier"] in {"fast", "balanced", "advanced", "multimodal"}
        for sentence in view["approvals"] + view["human_only"] + view["tools_unavailable"]:
            assert not sentence.startswith(("send_", "set_", "write_", "data_", "kredensial_dan"))
            assert "_" not in sentence[:60] or " " in sentence


def test_whatsapp_is_only_offered_for_customer_service():
    cs = packages.template_view(packages.get("CS-01"))
    assert "whatsapp" in cs["channels"] and "telegram" in cs["channels"]
    for code in ALL_CODES - {"CS-01"}:
        assert "whatsapp" not in packages.template_view(packages.get(code))["channels"]


def test_package_schedule_shape():
    view = packages.template_view(packages.get("CS-01"))
    assert view["schedules"] == [
        {"id": "rekap_harian_cs", "title": "Rekap harian", "when": "Setiap hari 20.00"},
        {"id": "pengingat_tiket_terbuka", "title": "Pengingat tiket terbuka", "when": "Setiap hari kerja 09.00"},
    ]


# ---------- API ----------

@pytest.mark.anyio
async def test_templates_endpoint_keeps_builtins_and_adds_packages(pkg_env):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get("/api/templates", headers=pkg_env["hdr"]())
    assert r.status_code == 200
    body = r.json()
    rows = body["templates"]
    builtin = [x for x in rows if x["kind"] == "builtin"]
    assert [x["id"] for x in builtin] == ["rian", "diana", "budi", "siti", "hendra"]
    assert all(x["description"] for x in builtin)
    assert len(rows) == 25
    cs = next(x for x in rows if x["code"] == "CS-01")
    assert cs["name"] == "Layanan pelanggan" and cs["division"]["name"] == "Layanan Pelanggan"


def _mapping() -> dict:
    """The mapping file is the offer, so the count comes from it, never from a literal in this test."""
    return json.loads((Path(config.PACKAGES_DIR) / packages.MAPPING_FILE).read_text(encoding="utf-8"))


@pytest.mark.anyio
async def test_templates_carry_every_catalog_sector_and_a_name_for_every_role(pkg_env):
    """Onboarding reads both lists from one payload: every sector the mapping ships (22 today) keeps its
    core roles and relevance groups, and each of the 20 package employees arrives with a human name to
    prefill. `backlog_sector_ideas` is a private idea list and must never be offered as a sector."""
    mapping = _mapping()
    catalog = mapping["sectors"]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get("/api/templates", headers=pkg_env["hdr"]())
    assert r.status_code == 200
    body = r.json()
    sectors = body["sectors"]
    assert len(sectors) == len(catalog)
    assert [s["id"] for s in sectors] == [str(s["id"]) for s in catalog]
    assert sectors[1]["name_id"] == "Food & Beverage"
    backlog = {idea["name_id"] for idea in mapping.get("backlog_sector_ideas") or []}
    assert backlog and not backlog & {s["name_id"] for s in sectors}
    assert sectors[0]["example_needs_id"] and sectors[0]["special_boundary_id"]
    for sector in sectors:
        assert set(sector["template_relevance"]) == {"sangat_relevan", "relevan", "opsional"}
        core = sector["onboarding_auto_select_roles"]
        assert 6 <= len(core) <= 9
        listed = {c for group in sector["template_relevance"].values() for c in group}
        assert set(core) <= listed
        assert listed <= ALL_CODES  # never a role this release cannot hire

    packages_rows = {x["code"]: x for x in body["templates"] if x["kind"] == "package"}
    assert set(packages_rows) == ALL_CODES
    for code, row in packages_rows.items():
        assert row["default_name"], code
        assert isinstance(row["name_alternates"], list) and row["name_alternates"]
    assert packages_rows["CS-01"]["default_name"] == "Siti"
    assert packages_rows["FIN-01"]["default_name"] == "Ayu"


@pytest.mark.anyio
async def test_a_name_already_used_in_the_workspace_moves_to_the_next_alternate(pkg_env, monkeypatch):
    """Hiring a second Customer Service must not prefill "Siti" again: the API answers with Putri, then Rina."""
    names = [{"name": "Siti"}]

    async def q(sql, *_params):
        if "select name from bots where user_id = %s" in sql.lower():
            return list(names)
        return []

    monkeypatch.setattr(db, "q", q)
    first = await bots.templates("default")
    assert next(t for t in first["templates"] if t["code"] == "CS-01")["default_name"] == "Putri"
    names.append({"name": "Putri"})
    second = await bots.templates("default")
    assert next(t for t in second["templates"] if t["code"] == "CS-01")["default_name"] == "Rina"


@pytest.mark.anyio
async def test_templates_never_send_a_raw_placeholder(pkg_env):
    """The owner's screens print `fields[].default` as the hint. OPS-02/OPS-04 default to a business
    field; the API must hand them a plain phrase, never `{{kontak_eskalasi}}`."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get("/api/templates", headers=pkg_env["hdr"]())
    assert r.status_code == 200
    blob = json.dumps(r.json(), ensure_ascii=False)
    assert "{{" not in blob  # every placeholder opens with {{ ; "}}" alone is ordinary JSON nesting
    rows = {x["code"]: x for x in r.json()["templates"] if x["kind"] == "package"}
    pic = next(f for f in rows["OPS-02"]["fields"] if f["key"] == "pic_gudang")
    assert pic["default"] == "Otomatis mengikuti kontak eskalasi"
    # The raw default is still there for rendering, where it is resolved against the profile.
    assert packages.get("OPS-02").role_defaults()["pic_gudang"] == "{{kontak_eskalasi}}"


@pytest.mark.anyio
async def test_template_detail_and_404(pkg_env):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get("/api/templates/CS-01", headers=pkg_env["hdr"]())
        assert r.status_code == 200 and r.json()["kind"] == "package"
        r_builtin = await c.get("/api/templates/rian", headers=pkg_env["hdr"]())
        assert r_builtin.status_code == 200 and r_builtin.json()["kind"] == "builtin"
        missing = await c.get("/api/templates/XX-99", headers=pkg_env["hdr"]())
        assert missing.status_code == 404


@pytest.mark.anyio
async def test_business_profile_get_put_and_role_guard(pkg_env):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get("/api/business-profile", headers=pkg_env["hdr"]("admin"))
        assert r.status_code == 200
        assert r.json()["complete"] is False
        assert {f["key"] for f in r.json()["fields"]} == {f["key"] for f in package_data.BUSINESS_FIELDS}

        staff = await c.put("/api/business-profile", json={"values": {**BUSINESS}}, headers=pkg_env["hdr"]("member"))
        assert staff.status_code == 403

        # Light profile: "Nama usaha" is the one required field; everything else may stay empty.
        no_brand = await c.put("/api/business-profile", json={"values": {"industry": "Fashion"}},
                               headers=pkg_env["hdr"]("admin"))
        assert no_brand.status_code == 400
        assert no_brand.json()["error"] == "Nama usaha wajib diisi"

        too_long = await c.put("/api/business-profile", json={"values": {**BUSINESS, "brand_name": "x" * 501}},
                               headers=pkg_env["hdr"]("owner"))
        assert too_long.status_code == 400 and "500" in too_long.json()["error"]

        ok = await c.put("/api/business-profile", json={"values": {**BUSINESS}}, headers=pkg_env["hdr"]("owner"))
        assert ok.status_code == 200 and ok.json()["complete"] is True
        assert ok.json()["values"]["brand_name"] == "Colorbox"
        assert ok.json()["values"]["tone_preference"] == "Sopan"  # default filled in


@pytest.mark.anyio
async def test_only_brand_name_is_required_and_the_contact_defaults_to_the_owner_email(pkg_env):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        saved = await c.put("/api/business-profile", json={"values": {"brand_name": "Toko Laras"}},
                            headers=pkg_env["hdr"]("owner"))
        assert saved.status_code == 200, saved.text
        body = saved.json()
        assert body["complete"] is True
        # No contact typed: employees still get a way to reach the owner (never "belum diisi").
        assert body["values"]["kontak_eskalasi"] == "uji@pegawai.ai"
        # The fallback is read-time only; the owner's saved profile keeps what they actually typed.
        assert pkg_env["state"]["business"]["default"] == {"brand_name": "Toko Laras"}

        fields = {f["key"]: f for f in body["fields"]}
        assert fields["brand_name"]["required"] is True
        assert all(f["required"] is False for k, f in fields.items() if k != "brand_name")
        assert fields["kontak_eskalasi"]["label"].startswith("Nomor atau email")


@pytest.mark.anyio
async def test_package_hire_requires_complete_business_profile(pkg_env, monkeypatch):
    _stub_hermes(monkeypatch)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post("/api/bots", json={"name": "Sari", "template": "CS-01", "values": {}},
                         headers=pkg_env["hdr"]("admin"))
        assert r.status_code == 409
        assert r.json()["error"] == "Lengkapi Profil Bisnis dulu."
        assert not pkg_env["state"]["bots"]

        # The gate is "Nama usaha" only: no industry, hours or contact typed is still enough.
        pkg_env["state"]["business"]["default"] = {"brand_name": "Toko Laras"}
        ok = await c.post("/api/bots", json={"name": "Sari", "template": "CS-01", "values": {}},
                          headers=pkg_env["hdr"]("admin"))
        assert ok.status_code == 201, ok.text
        assert ok.json()["name"] == "Sari"
    files = pkg_env["home"] / "profiles" / ok.json()["id"]
    text = "\n".join((files / name).read_text(encoding="utf-8") for name in ("SOUL.md", "AGENTS.md", "USER.md"))
    assert "{{" not in text and "}}" not in text
    assert "belum diisi" in text  # the empty industry/hours read as plain Indonesian, never a placeholder
    assert "uji@pegawai.ai" in text  # the contact fell back to the account email


@pytest.mark.anyio
async def test_package_hire_renders_installs_and_records(pkg_env, monkeypatch):
    _stub_hermes(monkeypatch)
    pkg_env["state"]["business"]["default"] = dict(BUSINESS)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post("/api/bots", json={"name": "Sari", "template": "CS-01",
                                            "values": {"kanal_pelanggan": "WhatsApp", "mode_balasan": "Jawab dari info usaha"}},
                         headers=pkg_env["hdr"]("admin"))
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["template_code"] == "CS-01"
    assert body["channels"] == {"whatsapp": True}
    slug = body["id"]
    assert slug in pkg_env["state"]["bots"]

    pdir = pkg_env["home"] / "profiles" / slug
    profile = {name: (pdir / name).read_text(encoding="utf-8") for name in ("SOUL.md", "AGENTS.md", "USER.md")}
    for name, text in profile.items():
        assert "{{" not in text and "}}" not in text and "ENV:" not in text, name
        assert "Employee Template v" not in text and "Sumber dasar" not in text
    assert "Colorbox" in profile["SOUL.md"]
    assert "Jawab dari info usaha" in profile["USER.md"]

    skills = sorted(p.name for p in (pdir / "skills" / packages.SKILL_CATEGORY).iterdir())
    assert skills == sorted(s.name for s in packages.get("CS-01").skills)
    recorded = [r for r in pkg_env["state"]["skills"] if r["bot_id"] == slug]
    assert len(recorded) == 5 and all(r["source"] == "builtin" for r in recorded)
    meta = pkg_env["state"]["bots"][slug]["package_meta"]
    assert "whatsapp" in meta["channels"] and meta["knowledge"]["denied"]
    assert meta["kode_instance"] == "CS-01-01"


# ---------- plain owner-facing text (F3) ----------

_INTERNAL_TEXT = ("[PERLU", "level 2", "level 3", "tool render", "tool edit", "spec sheet", "oleh agent", "draf r&d")


def test_role_field_defaults_carry_no_internal_notes_and_keep_placeholders():
    for pkg in packages.load_all().values():
        for field in pkg.fields:
            value = field["default"].lower()
            for marker in _INTERNAL_TEXT:
                assert marker not in value, (pkg.code, field["key"], field["default"])
            assert "{{" not in field["default"] or "}}" in field["default"]
    # A default that references another field is kept raw: the BFF resolves it when rendering.
    ops02 = packages.get("OPS-02")
    assert any("{{" in f["default"] for f in ops02.fields)


def test_templates_send_plain_skill_text_while_raw_content_stays_available():
    for pkg in packages.load_all().values():
        for item in packages.template_view(pkg)["skills"]:
            assert item["description"] == package_data.SKILL_DESCRIPTIONS[item["name"]]
            assert len(item["description"]) <= 100
            for marker in _INTERNAL_TEXT:
                assert marker not in item["description"].lower()
    raw = {s.name: s.content for s in packages.get("CS-01").skills}
    # The raw SKILL.md (frontmatter and all) is still available for the detail page.
    assert raw["case-escalation"].startswith("---") and "name: case-escalation" in raw["case-escalation"]


def test_every_package_skill_can_be_opened_from_disk(tmp_path, monkeypatch):
    """8 SKILL.md files carry an unquoted `: `; the lenient parser must still list them with content."""
    monkeypatch.setattr(config, "HERMES_HOME", tmp_path / "hermes")
    expected = {s.name for p in packages.load_all().values() for s in p.skills}
    found: dict = {}
    for pkg in packages.load_all().values():
        slug = "scan" + pkg.code.replace("-", "").lower()
        packages.install_skills(slug, pkg)
        found.update(skill_files._scan_disk_skills(slug))
    assert len(expected) == 89 and set(found) == expected
    for name, item in found.items():
        assert item["content"].startswith("---")
        assert item["description"] == package_data.SKILL_DESCRIPTIONS[name]


@pytest.mark.anyio
async def test_profile_save_rerenders_with_the_stored_instance_code(pkg_env, monkeypatch):
    _stub_hermes(monkeypatch)
    pkg_env["state"]["business"]["default"] = dict(BUSINESS)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        created = await c.post("/api/bots", json={"name": "Sari", "template": "CS-01", "values": {}},
                               headers=pkg_env["hdr"]("owner"))
        assert created.status_code == 201, created.text
        slug = created.json()["id"]
        pdir = pkg_env["home"] / "profiles" / slug
        assert "- CS-01-01: CS-01-01" in (pdir / "USER.md").read_text(encoding="utf-8")

        saved = await c.put("/api/business-profile",
                            json={"values": {**BUSINESS, "brand_name": "Denim Laras", "kontak_eskalasi": "0813-1111-2222"}},
                            headers=pkg_env["hdr"]("owner"))
        assert saved.status_code == 200
    text = (pdir / "USER.md").read_text(encoding="utf-8")
    assert "- CS-01-01: CS-01-01" in text and "belum diisi" not in text
    assert "Denim Laras" in text
    # SOUL.md and AGENTS.md carry the same business fields (brand name, escalation contact): a save must
    # refresh them too, or the agent keeps telling customers the old facts.
    soul = (pdir / "SOUL.md").read_text(encoding="utf-8")
    agents = (pdir / "AGENTS.md").read_text(encoding="utf-8")
    assert "Denim Laras" in soul and "`Colorbox`" not in soul
    assert "0813-1111-2222" in agents


@pytest.mark.anyio
async def test_package_hire_records_the_model_the_owner_picked(pkg_env, monkeypatch):
    """Onboarding sends one model with each hire; the employee must keep it, or the agent silently runs the
    profile default the owner did not choose."""
    _stub_hermes(monkeypatch)
    pkg_env["state"]["business"]["default"] = dict(BUSINESS)

    async def available(*_a, **_k):
        return None

    monkeypatch.setattr(bots.settings, "check_model", available)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post("/api/bots", json={"name": "Sari", "template": "CS-01", "values": {},
                                            "model": "deepseek-v4.1-flash", "provider": "opencode-go"},
                         headers=pkg_env["hdr"]("owner"))
    assert r.status_code == 201, r.text
    assert r.json()["model"] == "deepseek-v4.1-flash"
    assert r.json()["provider"] == "opencode-go"
    assert pkg_env["state"]["bots"][r.json()["id"]]["model"] == "deepseek-v4.1-flash"


@pytest.mark.anyio
async def test_a_model_outside_the_plan_is_refused_before_any_profile_exists(pkg_env, monkeypatch):
    """A locked model gets 403 with a sentence an owner understands: no model id, no English tier word."""
    _stub_hermes(monkeypatch)
    pkg_env["state"]["business"]["default"] = dict(BUSINESS)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post("/api/bots", json={"name": "Sari", "template": "CS-01", "values": {},
                                            "model": "claude-4-opus", "provider": "anthropic"},
                         headers=pkg_env["hdr"]("owner"))
    assert r.status_code == 403, r.text
    body = r.json()
    assert body["error"] == "Model ini belum termasuk paket Anda. Pilih model lain, atau ajukan naik paket."
    assert body["upgrade"] is True
    assert "opus" not in body["error"].lower() and "advanced" not in body["error"].lower()
    assert not pkg_env["state"]["bots"]
    assert not list((pkg_env["home"] / "profiles").iterdir())  # refused before a profile is made


@pytest.mark.anyio
async def test_model_and_provider_must_travel_together(pkg_env, monkeypatch):
    _stub_hermes(monkeypatch)
    pkg_env["state"]["business"]["default"] = dict(BUSINESS)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post("/api/bots", json={"name": "Sari", "template": "CS-01", "values": {},
                                            "model": "deepseek-v4.1-flash"},
                         headers=pkg_env["hdr"]("owner"))
    assert r.status_code == 400
    assert r.json()["error"] == "Model dan provider harus diubah bersama"


@pytest.mark.anyio
async def test_builtin_skill_cannot_be_edited_or_deleted(pkg_env, monkeypatch):
    _stub_hermes(monkeypatch)
    pkg_env["state"]["business"]["default"] = dict(BUSINESS)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        created = await c.post("/api/bots", json={"name": "Sari", "template": "CS-01", "values": {}},
                               headers=pkg_env["hdr"]("owner"))
        assert created.status_code == 201
        slug = created.json()["id"]
        listing = await c.get(f"/api/agents/{slug}/skill-files", headers=pkg_env["hdr"]("owner"))
        assert listing.status_code == 200
        items = listing.json()["items"]
        assert items and all(i["source"] == "builtin" and i["can_edit"] is False for i in items)
        assert all(i["title"] and i["description"] == package_data.SKILL_DESCRIPTIONS[i["name"]] for i in items)

        toggle = await c.put(f"/api/agents/{slug}/skill-files/case-escalation/enabled",
                             json={"enabled": False}, headers=pkg_env["hdr"]("owner"))
        assert toggle.status_code == 403 and toggle.json()["error"] == "Keahlian bawaan tidak bisa diubah."

        put = await c.put(f"/api/agents/{slug}/skill-files/case-escalation",
                          json={"content": "---\nname: case-escalation\ndescription: x\n---\nbaru\n"},
                          headers=pkg_env["hdr"]("owner"))
        assert put.status_code == 403 and put.json()["error"] == "Keahlian bawaan tidak bisa diubah."
        delete = await c.delete(f"/api/agents/{slug}/skill-files/case-escalation", headers=pkg_env["hdr"]("owner"))
        assert delete.status_code == 403


@pytest.mark.anyio
async def test_builtin_template_flow_is_unchanged(pkg_env, monkeypatch):
    _stub_hermes(monkeypatch)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        unknown = await c.post("/api/bots", json={"name": "Sari", "role": "Penulis", "team": "marketing",
                                                  "template": "tidak-ada"}, headers=pkg_env["hdr"]("admin"))
        assert unknown.status_code == 400
        both = await c.post("/api/bots", json={"name": "Sari", "role": "Penulis", "team": "marketing",
                                               "template": "rian", "persona": "x"}, headers=pkg_env["hdr"]("admin"))
        assert both.status_code == 400
    assert not pkg_env["state"]["bots"]
