"""The model catalog as the app shows it: the brands this installation has tested, the chat models each one serves,
and the three recommendations an owner picks from. Hermes lists providers and raw model ids (see settings.catalog);
this module decorates that answer and never changes what Hermes accepts.

Nothing here names a model version by hand. A display name is formatted from the real id, so a new version (or a
whole new family) of a tested brand shows up on its own; adding a brand later is one entry in TESTED_BRANDS.
"""
import asyncio
import re
from typing import Any

from . import cache, db, engine, subscription

# Tier is internal: it decides which plan may use a model and which three recommendations are shown. It is never a
# word on screen, so no tier label lives here.
_TIER_RANK = {"fast": 1, "balanced": 2, "advanced": 3}

# Brand names for the provider routes Hermes reports by slug, so the admin list reads a name and not "anthropic".
PROVIDER_NAMES = {
    "anthropic": "Claude (Anthropic)",
    "openai": "GPT (OpenAI)",
    "openai-codex": "GPT (OpenAI)",
    "gemini": "Gemini (Google)",
    "google": "Gemini (Google)",
    "deepseek": "DeepSeek",
    "opencode-go": "OpenCode Go",
    "opencode-zen": "OpenCode Zen",
    "openrouter": "OpenRouter",
    "xai": "Grok (xAI)",
    "groq": "Groq",
    "mistral": "Mistral",
    "together": "Together",
    "fireworks": "Fireworks",
    "ollama": "Ollama",
}

# The brands this installation has tested, in the order the picker shows them. `ids` match the raw model id (the id's
# own vendor prefix included, e.g. "anthropic/claude-sonnet-5.5"); `vendors` are the direct routes that serve the
# brand even when an id carries another spelling. One entry per brand: adding Qwen or Kimi later means adding a row.
TESTED_BRANDS: tuple[dict[str, Any], ...] = (
    {
        "brand": "DeepSeek",
        "logo": "deepseek",
        "ids": (r"^(?:deepseek[/-])?deepseek(?:[-_.]|$)",),
        "vendors": ("deepseek",),
    },
    {
        "brand": "Gemini",
        "logo": "gemini",
        "ids": (r"^(?:google[/-])?gemini(?:[-_.]|$)", r"^google/"),
        "vendors": ("gemini", "google"),
        # Google's open-weight Gemma is a different product than Gemini.
        "exclude": r"(?:^|/)gemma",
    },
    {
        "brand": "Claude",
        "logo": "claude",
        "ids": (r"^(?:anthropic[/-])?claude(?:[-_.]|$)", r"^anthropic/"),
        "vendors": ("anthropic", "claude"),
    },
    {
        "brand": "GPT",
        "logo": "gpt",
        "ids": (r"^(?:openai[/-])?gpt(?:[-_.]|$)", r"^openai/"),
        "vendors": ("openai", "openai-codex"),
        # OpenAI's open-weight gpt-oss is hosted by third parties and not the GPT the brand stands for.
        "exclude": r"(?:^|/)gpt-oss",
    },
)

# Routes in the order a duplicate is preferred after a direct vendor route: the aggregator an owner's key reaches.
_ROUTE_ORDER = (
    "deepseek", "gemini", "google", "anthropic", "claude", "openai", "openai-codex",
    "opencode-zen", "opencode-go", "openrouter", "opencode",
)

# Ids that are not chat models: images, audio and speech, embeddings, music, the media helpers, policy filters and
# the batch rate of an otherwise real model. `~name` is a moving alias, and is dropped with them.
_NOT_CHAT = re.compile(
    r"image|imagen|dall-e|audio|tts|speech|transcri|whisper|embed|music|lyria|nano-banana|legal|guard|"
    r"moderation|rerank|veo|sora"
)

# Words a model id splits into that are names, not syllables. Everything else is capitalised as written.
_WORDS = {
    "ai": "AI",
    "api": "API",
    "gpt": "GPT",
    "glm": "GLM",
    "llm": "LLM",
    "hy": "HY",
    "claude": "Claude",
    "deepseek": "DeepSeek",
    "gemini": "Gemini",
    "llama": "Llama",
    "mistral": "Mistral",
    "minimax": "MiniMax",
    "mimo": "MiMo",
    "qwen": "Qwen",
    "kimi": "Kimi",
    "grok": "Grok",
}
_TOKEN = re.compile(r"[A-Za-z]+|\d+(?:\.\d+)*[kbm]?")
# A dated build suffix: "-1017", "-20251001", "-05-20". It never belongs on screen; an alias and its snapshot are
# the same model, so they also collapse into one row.
_DATED = re.compile(r"-(?:\d{4}|\d{8}|\d{2}-\d{2})$")
_VERSION = re.compile(r"\d+(?:[.-]\d+){0,2}")


def model_label(model_id: str | None) -> str:
    """A readable name for one model id, formatted from the id itself:
    "deepseek-v4.1-flash" -> "DeepSeek V4.1 Flash", "claude-sonnet-5-5" -> "Claude Sonnet 5.5",
    "gemini-2.5-pro" -> "Gemini 2.5 Pro", "openai/gpt-5.4-mini" -> "GPT 5.4 Mini"."""
    raw = _undated((model_id or "").strip().split("/")[-1])
    words: list[str] = []
    for part in _TOKEN.findall(raw):
        low = part.lower()
        if part[0].isdigit():
            # A one-letter name glued to its version ("v4.1", "k3.1", "o1") is one word: V4.1, K3.1, O1.
            if words and len(words[-1]) == 1 and words[-1].isalpha():
                words[-1] = words[-1].upper() + part
            else:
                words.append(part.upper() if low[-1:] in "kbm" else part)
        elif low in _WORDS:
            words.append(_WORDS[low])
        else:
            words.append(part[0].upper() + part[1:])
    label = " ".join(words) or raw
    while re.search(r"(?<=\d) (?=\d)", label):
        label = re.sub(r"(?<=\d) (?=\d)", ".", label, count=1)
    return label


def provider_name(slug: str | None, fallback: str | None = None) -> str:
    """The brand shown for a provider route: its known name, else the name Hermes gives, else the slug."""
    key = (slug or "").strip().lower()
    return PROVIDER_NAMES.get(key) or (fallback or "").strip() or key or "Penyedia AI"


def _plan_tiers(plan: dict[str, Any] | None) -> list[str]:
    return list(subscription.plan_limits(plan or {}).get("allowed_model_tiers") or [])


def _cheapest_plan(tier: str, plans: list[dict[str, Any]]) -> str | None:
    """Name of the cheapest plan (plans come ordered by their own sort) whose tiers include `tier`."""
    for p in plans:
        if tier in subscription.plan_limits(p)["allowed_model_tiers"]:
            return str(p.get("name") or p.get("id") or "").strip() or None
    return None


def _base_id(model_id: str | None) -> str:
    """The model's own name without its vendor prefix: "anthropic/claude-haiku-5.5" -> "claude-haiku-5.5"."""
    return (model_id or "").strip().rsplit("/", 1)[-1].lower()


def _undated(name: str) -> str:
    """Drop a dated build suffix so an alias and its snapshot count as the same model."""
    return _DATED.sub("", name)


def _skipped(model_id: str | None) -> bool:
    """Ids no owner should ever read: batch rates, moving aliases, and anything that is not a chat model."""
    low = (model_id or "").strip().lower()
    return ":batch" in low or low.startswith("~") or "/~" in low or bool(_NOT_CHAT.search(low))


def _version(name: str) -> tuple[int, ...]:
    """The version numbers inside a model name, for preferring the newest one: "gemini-3.8-flash" -> (3, 8)."""
    first = _VERSION.search(_undated(name))
    if not first:
        return ()
    return tuple(int(part) for part in re.split(r"[.-]", first.group(0))[:2])


def _brand_of(model_id: str, slug: str) -> dict[str, Any] | None:
    """The tested brand a raw model belongs to, by the id's own vendor/name or by its direct route."""
    low = model_id.strip().lower()
    for entry in TESTED_BRANDS:
        if entry.get("exclude") and re.search(entry["exclude"], low):
            return None
    for entry in TESTED_BRANDS:
        if any(re.search(pattern, low) for pattern in entry["ids"]):
            return entry
    route = slug.strip().lower()
    for entry in TESTED_BRANDS:
        if route in entry["vendors"]:
            return entry
    return None


def _route_rank(slug: str, entry: dict[str, Any]) -> int:
    """0 for a direct vendor route, then the aggregator order; an unknown route comes last."""
    low = slug.strip().lower()
    if low in entry["vendors"]:
        return 0
    if low in _ROUTE_ORDER:
        return 1 + _ROUTE_ORDER.index(low)
    return len(_ROUTE_ORDER) + 1


def _family(name: str) -> str:
    """The name without its version and size tokens: "Claude Sonnet 5.5" -> "claude sonnet"."""
    return " ".join(word for word in name.split() if not any(ch.isdigit() for ch in word)).casefold()


def _catalog_rows(
    providers: list[dict[str, Any]], allowed_tiers: list[str], plans: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """One row per chat model of a tested brand, duplicates collapsed, in brand order then newest first.

    A duplicate is the same formatted name from another provider or a dated snapshot of the same model; the direct
    provider wins over an aggregator, and the undated alias wins over a dated copy."""
    best: dict[str, tuple[tuple[Any, ...], str, dict[str, Any]]] = {}
    for p in providers:
        slug = str(p.get("slug") or "")
        for model in p.get("models") or []:
            if not isinstance(model, str) or _skipped(model):
                continue
            entry = _brand_of(model, slug)
            if not entry:
                continue
            name = model_label(model)
            tier = subscription.classify_model_tier(model)
            allowed = tier in allowed_tiers
            unlocked_by = None if allowed else _cheapest_plan(tier, plans)
            row = {
                "provider": slug,
                "provider_name": entry["brand"],
                "brand": entry["brand"],
                "logo": entry["logo"],
                "model": model,
                "key": f"{slug}|{model}",
                "name": name,
                "tier": tier,
                "allowed": allowed,
                "locked_reason": ""
                if allowed
                else (f"Tersedia di paket {unlocked_by}" if unlocked_by else "Belum tersedia di paket mana pun"),
            }
            rank = (
                _route_rank(slug, entry),
                1 if _DATED.search(model) else 0,
                len(_base_id(model)),
                _base_id(model),
            )
            key = name.casefold()
            current = best.get(key)
            if current is None or rank < current[0]:
                best[key] = (rank, entry["brand"], row)

    order = {entry["brand"]: i for i, entry in enumerate(TESTED_BRANDS)}
    rows = [row for _rank, _brand, row in best.values()]
    rows.sort(key=lambda r: (order[r["brand"]], _newest_key(r)))
    return rows


def _newest_key(row: dict[str, Any]) -> tuple[Any, ...]:
    """Newest first: version descending, then the raw id, so equal versions stay deterministic."""
    version = (_version(row["model"]) + (0, 0))[:2]
    return (-version[0], -version[1], row["model"].lower())


def _recommended(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The three cards for one brand: the newest model of each internal tier, in that order (cheapest first).

    A tier a brand does not serve is filled from the newest distinct families, so a brand with only two tiers still
    offers three honest choices instead of a gap. No tier word is ever attached to a card."""
    picked: list[dict[str, Any]] = []
    keys: set[str] = set()
    families: set[str] = set()
    by_tier: dict[str, dict[str, Any]] = {}
    for row in rows:
        by_tier.setdefault(row["tier"], row)
    for tier in ("fast", "balanced", "advanced"):
        row = by_tier.get(tier)
        if row:
            picked.append(row)
            keys.add(row["key"])
            families.add(_family(row["name"]))
    if len(picked) < 3:
        for row in rows:
            if len(picked) >= 3:
                break
            family = _family(row["name"])
            if row["key"] in keys or family in families:
                continue
            picked.append(row)
            keys.add(row["key"])
            families.add(family)
    if len(picked) < 3:
        for row in rows:
            if len(picked) >= 3:
                break
            if row["key"] not in keys:
                picked.append(row)
                keys.add(row["key"])
    picked.sort(key=lambda r: (_TIER_RANK.get(r["tier"], 2), rows.index(r)))
    return picked[:3]


def _brand_groups(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The payload the picker reads: one entry per served brand, its three recommendations and every chat model."""
    groups: list[dict[str, Any]] = []
    for entry in TESTED_BRANDS:
        models = [row for row in rows if row["brand"] == entry["brand"]]
        if not models:
            continue
        groups.append(
            {
                "brand": entry["brand"],
                "logo": entry["logo"],
                "recommended": _recommended(models),
                "models": models,
            }
        )
    return groups


def _resolve_install_default(
    providers: list[dict[str, Any]], install_default: dict[str, Any] | None
) -> tuple[str, str] | None:
    """The provider route this installation actually serves its own default model on, or None when it serves none.

    Hermes may name the route in its own spelling ("opencode") while the model list calls it "opencode-zen", so a
    shared prefix counts, then an exact model, then a dated build of the same name."""
    d = install_default or {}
    model = str(d.get("model") or "").strip()
    if not model:
        return None
    route = str(d.get("provider") or "").strip().lower()
    wanted = _base_id(model)
    best: tuple[int, int, int, int, str, str] | None = None
    for pi, p in enumerate(providers):
        slug = str(p.get("slug") or "").lower()
        for mi, m in enumerate(p.get("models") or []):
            if not isinstance(m, str) or _skipped(m):
                continue
            name = _base_id(m)
            if name != wanted and _undated(name) != _undated(wanted):
                continue
            same_route = 0 if route and slug == route else 1 if route and (slug.startswith(route) or route.startswith(slug)) else 2
            cand = (same_route, 0 if name == wanted else 1, pi, mi, slug, m)
            if best is None or cand < best:
                best = cand
    return (best[4], best[5]) if best else None


def _default_model(
    providers: list[dict[str, Any]],
    rows: list[dict[str, Any]],
    allowed_tiers: list[str],
    install_default: dict[str, Any] | None,
) -> str | None:
    """What a new employee starts on: the installation's own default model, then the cheapest model this plan covers.

    The installation's default is the honest answer (it is what the machine is configured for and what its own
    built-in employee runs on) as long as the plan includes its tier. Only then fall back to the cheapest model the
    plan allows; never to the most expensive one."""
    hit = _resolve_install_default(providers, install_default)
    if hit:
        slug, model = hit
        wanted = _undated(_base_id(model))
        matches = [r for r in rows if _undated(_base_id(r["model"])) == wanted]
        if matches:
            exact = next((r for r in matches if r["key"] == f"{slug}|{model}"), None)
            same_route = next((r for r in matches if r["provider"] == slug), None)
            chosen = exact or same_route or matches[0]
            if chosen["tier"] in allowed_tiers:
                return chosen["key"]
        elif subscription.classify_model_tier(model) in allowed_tiers:
            # The installation default is outside the tested brands; it is still the honest default when allowed.
            return f"{slug}|{model}"
    allowed = [r for r in rows if r["allowed"]]
    if not allowed:
        return None
    return min(allowed, key=lambda r: (_TIER_RANK.get(r["tier"], 0), rows.index(r)))["key"]


def catalog_view(
    providers: list[dict[str, Any]],
    plan: dict[str, Any] | None,
    plans: list[dict[str, Any]] | None = None,
    install_default: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Decorate Hermes's providers with the tested brands, names, recommendations and this plan's access. Pure: no I/O.

    `providers` is settings.catalog's list ({slug, name, models, own}); `plan` is the workspace's plan row; `plans`
    every plan in price order, used to name the cheapest one that unlocks a model; `install_default` is the model
    the installation is configured with ({model, provider}), which a new employee starts on. A locked model stays
    listed with its `locked_reason`: the owner sees what a higher package adds instead of a choice that is silently
    missing. `models` is the flat list of chat models; `brands` is the brand-first list the picker reads;
    `providers` stays the technical list for the admin screens."""
    plans = plans or []
    allowed_tiers = _plan_tiers(plan)
    rows = _catalog_rows(providers, allowed_tiers, plans)
    groups = _brand_groups(rows)
    models = [row for group in groups for row in group["models"]]

    # The technical list every admin screen already reads: one entry per raw model, named and tiered for plan access.
    decorated: list[dict[str, Any]] = []
    for p in providers:
        slug = str(p.get("slug") or "")
        name = provider_name(slug, str(p.get("name") or ""))
        infos = []
        for m in p.get("models") or []:
            if not isinstance(m, str):
                continue
            tier = subscription.classify_model_tier(m)
            allowed = tier in allowed_tiers
            unlocked_by = None if allowed else _cheapest_plan(tier, plans)
            infos.append(
                {
                    "id": m,
                    "key": f"{slug}|{m}",
                    "name": model_label(m),
                    "tier": tier,
                    "allowed": allowed,
                    "locked_reason": ""
                    if allowed
                    else (f"Tersedia di paket {unlocked_by}" if unlocked_by else "Belum tersedia di paket mana pun"),
                }
            )
        decorated.append({**p, "slug": slug, "name": name, "models_info": infos})

    default_model = _default_model(providers, models, allowed_tiers, install_default)
    plan_id = str((plan or {}).get("id") or "starter")
    return {
        "plan": {
            "id": plan_id,
            "name": str((plan or {}).get("name") or plan_id),
            "allowed_tiers": allowed_tiers,
            "default_model": default_model,
        },
        "default_model": default_model,
        "models": models,
        "brands": groups,
        "providers": decorated,
    }


_PLANS_CACHE = cache.TTLCache(max_entries=4, default_ttl=300.0)


async def list_plans_for_catalog() -> list[dict[str, Any]]:
    hit = _PLANS_CACHE.get("catalog")
    if hit is not None:
        return hit
    rows = await db.q("select id, name, allowed_model_tiers from plans order by sort, id") or []
    _PLANS_CACHE.set("catalog", rows)
    return rows


async def decorate(
    user_id: str, providers: list[dict[str, Any]], install_default: dict[str, Any] | None = None
) -> dict[str, Any]:
    """The same view for one workspace, read fresh: a plan change shows up on the next request, not in five minutes."""
    plan, plans = await asyncio.gather(engine.get_plan(user_id), list_plans_for_catalog())
    return catalog_view(providers, plan, plans, install_default)
