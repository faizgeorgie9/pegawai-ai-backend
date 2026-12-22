"""Workspace settings (per user), the model catalog Hermes serves, and the model parameters sent on runs.
Settings are one JSON row merged over DEFAULTS. Model/provider/reasoning_effort exist per bot only; nothing is sent to Hermes
when a bot has none (Hermes then uses the profile default). Old workspace model keys in the row are ignored."""
import asyncio
import json
import re
import time

from ruamel.yaml import YAML

from . import db, hermes, knowledge, tenancy
from .errors import ApiError

EFFORTS = ("none", "minimal", "low", "medium", "high", "xhigh")
TIMEZONES = ("Asia/Jakarta", "Asia/Makassar", "Asia/Jayapura")  # WIB, WITA, WIT
RETENTION_DAYS = 90  # db.cleanup_loop deletes tool-event logs older than this
DEFAULTS = {
    "company_name": "", "language": "id", "timezone": "Asia/Jakarta",  # filled from the workspace, never a brand
    "notify": {"done": True, "failed": True, "input": True},
}
_MODEL = re.compile(r"^[\w.:/@+-]{1,120}$")
_PROVIDER = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
RUN_FIELDS = ("model", "provider", "reasoning_effort")


def clean_run_fields(body: dict) -> dict:
    """Validate model / provider / reasoning_effort of a PATCH body (only the keys present). Pure: no I/O.
    model and provider travel together: both set or both null (Hermes resolves credentials by the provider)."""
    out: dict = {}
    for k in RUN_FIELDS:
        if k in body:
            out[k] = body[k]
    if ("model" in out) != ("provider" in out):
        raise ApiError(400, "Model dan provider harus diubah bersama")
    if out.get("model") is not None or out.get("provider") is not None:
        if not isinstance(out.get("model"), str) or not _MODEL.match(out["model"]):
            raise ApiError(400, "Model tidak valid")
        if not isinstance(out.get("provider"), str) or not _PROVIDER.match(out["provider"]):
            raise ApiError(400, "Provider tidak valid")
    if out.get("reasoning_effort") is not None and out["reasoning_effort"] not in EFFORTS:
        raise ApiError(400, "Tingkat berpikir harus salah satu dari: " + ", ".join(EFFORTS))
    return out


def merge_run_params(bot: dict) -> dict:
    """Request fields for POST /v1/runs from the bot's own model (with its provider) and reasoning_effort. Only what is set
    is returned."""
    out: dict = {}
    if bot.get("model") and bot.get("provider"):
        out.update(model=bot["model"], provider=bot["provider"])
    effort = bot.get("reasoning_effort")
    if effort:
        out["model_options"] = {"reasoning_effort": effort}
    return out


def clean_settings(body: dict) -> dict:
    """Validate a PATCH /api/settings body; returns only the keys to change. Pure: no I/O."""
    unknown = sorted(set(body) - set(DEFAULTS))
    if unknown:
        raise ApiError(400, "Kolom tidak dikenal: " + ", ".join(unknown))
    if not body:
        raise ApiError(400, "Tidak ada yang diubah")
    out: dict = {}
    if "company_name" in body:
        v = body["company_name"]
        v = " ".join(v.split()) if isinstance(v, str) else ""
        if not 1 <= len(v) <= 40:
            raise ApiError(400, "Nama perusahaan wajib diisi (maksimal 40 karakter)")
        out["company_name"] = v
    if "language" in body:
        if body["language"] != "id":
            raise ApiError(400, "Saat ini hanya Bahasa Indonesia")
        out["language"] = "id"
    if "timezone" in body:
        if body["timezone"] not in TIMEZONES:
            raise ApiError(400, "Zona waktu tidak dikenal")
        out["timezone"] = body["timezone"]
    if "notify" in body:
        n = body["notify"]
        if not isinstance(n, dict) or not n or set(n) - set(DEFAULTS["notify"]) or not all(isinstance(v, bool) for v in n.values()):
            raise ApiError(400, "Notifikasi harus berisi done, failed, input (true atau false)")
        out["notify"] = n
    return out


async def get(user_id: str, actor: str | None = None) -> dict:
    """The business settings of tenant `user_id`, with the notification choices of the signed-in person `actor`."""
    actor = actor or user_id
    rows = {r["user_id"]: r["data"] or {} for r in await db.q("select user_id, data from settings where user_id = any(%s)", [user_id, actor])}
    data = rows.get(user_id, {})
    out = {**DEFAULTS, **{k: v for k, v in data.items() if k in DEFAULTS},
           "notify": {**DEFAULTS["notify"], **(rows.get(actor, {}).get("notify") or {})}}
    if "company_name" not in data:
        # No stored name yet: the business is whoever signed up (its workspace / account name), never "Colorbox"
        # for a business that is not Colorbox. The first save stores it like any other setting.
        owner = await db.q1(
            "select coalesce(nullif(btrim(w.name), ''), nullif(btrim(users.company), ''), nullif(btrim(users.name), '')) as name "
            "from users left join workspaces w on w.id = users.workspace_id where users.id = %s", user_id)
        if (owner or {}).get("name"):
            out["company_name"] = owner["name"]
    return out


async def patch(user_id: str, body: dict, actor: str, admin: bool) -> dict:
    """Notification choices belong to the person who sets them; everything else belongs to the business (owner and admins)."""
    ch = clean_settings(body)
    if set(ch) - {"notify"} and not admin:
        raise ApiError(403, "Hanya pemilik atau admin usaha yang dapat mengubah pengaturan ini.")
    saves = []
    if "notify" in ch:
        saves.append((actor, {"notify": {**(await get(user_id, actor))["notify"], **ch.pop("notify")}}))
    if ch:
        saves.append((user_id, ch))
    for who, data in saves:
        await db.ex("insert into settings (user_id, data) values (%s, %s) on conflict (user_id) do update "
                    "set data = settings.data || excluded.data, updated_at = now()", who, json.dumps(data))
    return await get(user_id, actor)


async def run_params(bot_id: str) -> dict:
    row = await db.q1("select model, provider, reasoning_effort from bots where id = %s", bot_id)
    return merge_run_params(row or {})


# ---------- model catalog ----------

_cache: dict[tuple[str, str], dict] = {}
_CRED_TO_HERMES_SLUGS: dict[str, tuple[str, ...]] = {
    "gemini": ("gemini", "google"),
    "opencode-zen": ("opencode-zen", "opencode"),
}


def invalidate_model_cache(user_id: str | None = None, bot_id: str | None = None) -> None:
    """Clear per-(user_id, bot_id) model catalog cache entries."""
    if user_id is None:
        _cache.clear()
        return
    for k in list(_cache):
        if k[0] == user_id and (bot_id is None or k[1] == bot_id):
            _cache.pop(k, None)


async def catalog(user_id: str, bot_id: str | None = None) -> dict:
    """Providers available to `(user_id, bot_id)` from Hermes GET /api/model/options. Cached 5 minutes per (user_id, bot_id)."""
    anchored = False
    if bot_id:
        bot = await db.q1("select id from bots where id = %s and user_id = %s and deleted_at is null and archived_at is null", bot_id, user_id)
        if not bot:
            raise ApiError(404, "Bot tidak ditemukan")
    else:
        bot = await db.q1("select id from bots where user_id = %s and deleted_at is null and archived_at is null order by builtin desc, created_at limit 1", user_id)
        if not bot:
            # A workspace that has hired nobody yet (a fresh signup) still needs the model list: the first hire is
            # chosen from it. Providers are a property of the installation, not of one employee, so the catalog asks
            # the one profile this server ships (a builtin), else the oldest profile, read-only.
            bot = await db.q1("select id from bots where deleted_at is null and archived_at is null order by builtin desc, created_at limit 1")
            anchored = True
        if not bot:
            raise ApiError(404, "Belum ada agen")

    target_bot_id = bot["id"]
    cache_key = (user_id, target_bot_id)
    cached = _cache.get(cache_key)
    if cached and time.monotonic() - cached["at"] < 300:
        return cached["data"]

    r = await hermes.call(target_bot_id, "GET", "/api/model/options", timeout=30)
    connected_slugs: set[str] = set()
    try:
        for crow in (await db.q("select provider from ai_credentials where user_id = %s and status = 'ok'", user_id)) or []:
            p = str(crow.get("provider") or "").lower()
            if p:
                connected_slugs.update(_CRED_TO_HERMES_SLUGS.get(p, (p,)))
    except Exception:
        connected_slugs = set()

    try:
        d = r.json()
        provs = [
            {
                "slug": p["slug"],
                "name": p.get("name") or p["slug"],
                "models": [m for m in p["models"] if isinstance(m, str)],
                "own": str(p.get("slug") or "").lower() in connected_slugs,
            }
            for p in d["providers"]
            if p.get("models") and (p.get("authenticated") or str(p.get("slug") or "").lower() in connected_slugs)
        ]
    except (ValueError, KeyError, TypeError):
        provs = None
    if r.status_code != 200 or provs is None:
        raise ApiError(502, "Daftar model belum bisa dibaca. Coba lagi sebentar")
    # With no employee of its own there is no profile default to report: "Bawaan" stays unspecific and the plan's
    # own default_model (models_catalog) is what the first hire starts from. `install_default` names the model the
    # installation itself is configured with either way, so the curated list can offer it as the honest default.
    data = {
        "default": (
            {"model": None, "provider": None, "reasoning_effort": None}
            if anchored
            else {"model": d.get("model"), "provider": d.get("provider"), "reasoning_effort": profile_effort(target_bot_id)}
        ),
        "install_default": {"model": d.get("model"), "provider": d.get("provider")},
        "providers": provs,
    }
    _cache[cache_key] = {"at": time.monotonic(), "data": data}
    return data


HERMES_EFFORTS = ("none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra")


def profile_effort(slug: str) -> str | None:
    """What "Default" resolves to for the thinking level: agent.reasoning_effort of the profile config.yaml; Hermes documents an
    empty/unset value as "medium" (docs/user-guide/configuration.md, section Reasoning Effort). No Hermes API exposes it, so this
    reads that one key from config.yaml (never .env). None when the file or value cannot be read."""
    try:
        data = YAML(typ="safe").load((hermes.profile_dir(slug) / "config.yaml").read_text(encoding="utf-8")) or {}
        raw = (data.get("agent") or {}).get("reasoning_effort")
    except Exception:
        return None
    raw = str(raw).strip().lower() if raw is not None else ""
    if not raw:
        return "medium"
    return raw if raw in HERMES_EFFORTS else None


async def check_model(user_id: str, model: str | None, provider: str | None, bot_id: str | None = None) -> None:
    """A model/provider pair is accepted only when Hermes lists it (Hermes would reject anything else at run time)."""
    if model is None:
        return
    cat = await catalog(user_id, bot_id=bot_id)
    if not any(p["slug"] == provider and model in p["models"] for p in cat["providers"]):
        raise ApiError(400, "Model itu tidak tersedia di provider yang dipilih")


# ---------- read-only overviews ----------

def _approval_mode(slug: str) -> str | None:
    try:
        data = YAML(typ="safe").load((hermes.profile_dir(slug) / "config.yaml").read_text(encoding="utf-8")) or {}
        mode = (data.get("approvals") or {}).get("mode")
        return mode if isinstance(mode, str) else None
    except Exception:
        return None


def knowledge_docs(tenant_id: str) -> list[dict]:
    """The documents knowledge.py loads into Colorbox runs, with version and date (read only for now). Every other
    workspace has no builtin material: it shows only its own documents (see Pengetahuan)."""
    if not tenancy.is_colorbox(tenant_id):
        return []
    dates = [r.get("accessed_date") for r in knowledge.cs_register().values() if r.get("accessed_date")]
    hub = knowledge.marketing_bundle()
    return [
        {"id": "colorbox-hub", "title": "Colorbox Hub", "workflow": "marketing", "version": None, "date": knowledge.HUB_ACCESSED,
         "files": [{"name": f["id"], "title": f["title"]} for f in hub]},
        {"id": "cs-v2.1", "title": "CS v2.1", "workflow": "cs", "version": f"{knowledge.INSTRUCTIONS_VERSION} (data {knowledge.knowledge_version()})",
         "date": max(dates) if dates else None,
         "files": [{"name": p.name, "title": p.name} for p in (knowledge.CS_INSTRUCTIONS, knowledge.CS_KNOWLEDGE, knowledge.CS_REGISTER)]},
    ]


async def export_history(user_id: str) -> dict:
    """All chat history of the user as one JSON document: every owned session with its messages (read from Hermes) and every
    group with its stored messages. A session Hermes cannot return is listed with `error` instead of failing the whole export."""
    bots = await db.q("select id, name from bots where user_id = %s and deleted_at is null order by builtin desc, created_at, id", user_id)
    owned = await db.q("select session_id, bot_id from chat_sessions where user_id = %s", user_id)
    gate = asyncio.Semaphore(4)

    async def messages(bot: str, sid: str):
        async with gate:
            try:
                r = await hermes.call(bot, "GET", f"/api/sessions/{sid}/messages")
                return r.json().get("data", []) if r.status_code == 200 else None
            except (ApiError, ValueError, AttributeError):
                return None

    async def one(b: dict) -> dict:
        ids = {o["session_id"] for o in owned if o["bot_id"] == b["id"]}
        try:
            r = await hermes.call(b["id"], "GET", "/api/sessions?limit=200")
            rows = [s for s in r.json().get("data", []) if s.get("id") in ids] if r.status_code == 200 else []
        except (ApiError, ValueError):
            rows = []
        msgs = await asyncio.gather(*(messages(b["id"], s["id"]) for s in rows))
        return {"bot_id": b["id"], "name": b["name"],
                "sessions": [{"id": s["id"], "title": s.get("title"), "started_at": s.get("started_at"),
                              "last_active": s.get("last_active"), **({"messages": m} if m is not None else {"error": "Pesan tidak terbaca"})}
                             for s, m in zip(rows, msgs)]}

    out_bots = await asyncio.gather(*(one(b) for b in bots))
    groups = []
    for g in await db.q("select id, name from groups where user_id = %s and deleted_at is null order by created_at", user_id):
        msgs = await db.q("select author, bot_id, text, created_at from group_messages where group_id = %s order by id", g["id"])
        groups.append({"id": str(g["id"]), "name": g["name"], "messages": msgs})
    return {"exported_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "bots": out_bots, "groups": groups}
