"""The model catalog as the app shows it: a short curated list in the owner's words, the plan's tiers, and the one
default model a new employee starts on. Hermes lists providers and raw model ids (see settings.catalog); this module
decorates that answer and never changes what Hermes accepts."""
import re
from typing import Any

from . import db, engine, subscription

# What the three tiers mean, in the owner's words. The keys are subscription.classify_model_tier's answer.
TIER_PLAIN = {"fast": "Cepat & hemat", "balanced": "Seimbang", "advanced": "Paling pintar"}
_TIER_RANK = {"fast": 1, "balanced": 2, "advanced": 3}

# Brand names for the provider routes Hermes reports by slug, so a card reads "Claude (Anthropic)" and not "anthropic".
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

# The short list an owner sees, in one table: one row per brand and tier slot. `patterns` are tried in order (the
# first pattern this installation serves wins, so a newer id earlier in the list is preferred); within a pattern the
# `providers` order decides, direct providers before aggregators. A row that matches nothing here is simply omitted,
# and no technical route name ever reaches the screen: the row is shown under its `brand`.
CURATED_MODELS: tuple[dict[str, Any], ...] = (
    {
        "brand": "DeepSeek",
        "label": "DeepSeek Flash",
        "tier": "fast",
        "patterns": (r"^deepseek-v4\.1-flash$", r"^deepseek-v4-flash$", r"^deepseek-flash$"),
        "providers": ("deepseek", "opencode-zen", "opencode-go", "openrouter", "opencode"),
    },
    {
        "brand": "DeepSeek",
        "label": "DeepSeek Pro",
        "tier": "balanced",
        "patterns": (r"^deepseek-v4\.1-pro$", r"^deepseek-v4-pro$"),
        "providers": ("deepseek", "opencode-zen", "opencode-go", "openrouter", "opencode"),
    },
    {
        "brand": "Gemini",
        "label": "Gemini Flash",
        "tier": "fast",
        "patterns": (r"^gemini-\d+(?:\.\d+)?-flash$", r"^gemini-flash-latest$"),
        "providers": ("gemini", "google", "opencode-zen", "opencode-go", "openrouter"),
    },
    {
        "brand": "Gemini",
        "label": "Gemini Pro",
        "tier": "advanced",
        "patterns": (r"^gemini-\d+(?:\.\d+)?-pro$", r"^gemini-\d+(?:\.\d+)?-pro-preview$", r"^gemini-pro-latest$"),
        "providers": ("gemini", "google", "opencode-zen", "opencode-go", "openrouter"),
    },
    {
        "brand": "Claude",
        "label": "Claude Haiku",
        "tier": "fast",
        "patterns": (r"^claude-haiku-\d+\.\d+$", r"^claude-haiku-\d+(?:-\d+)?$"),
        "providers": ("anthropic", "opencode-zen", "opencode-go", "openrouter", "claude"),
    },
    {
        "brand": "Claude",
        "label": "Claude Sonnet",
        "tier": "balanced",
        "patterns": (r"^claude-sonnet-\d+\.\d+$", r"^claude-sonnet-\d+(?:-\d+)?$"),
        "providers": ("anthropic", "opencode-zen", "opencode-go", "openrouter", "claude"),
    },
    {
        "brand": "Claude",
        "label": "Claude Opus",
        "tier": "advanced",
        "patterns": (r"^claude-opus-\d+\.\d+$", r"^claude-opus-\d+(?:-\d+)?$"),
        "providers": ("anthropic", "opencode-zen", "opencode-go", "openrouter", "claude"),
    },
    {
        "brand": "GPT",
        "label": "GPT Mini",
        "tier": "fast",
        "patterns": (r"^gpt-\d+(?:\.\d+)?-mini$", r"^gpt-\d+(?:\.\d+)?-nano$"),
        "providers": ("openai", "openai-codex", "opencode-zen", "opencode-go", "openrouter"),
    },
    {
        "brand": "GPT",
        "label": "GPT",
        "tier": "balanced",
        "patterns": (r"^gpt-\d+(?:\.\d+)?(?:-luna)?$",),
        "providers": ("openai", "openai-codex", "opencode-zen", "opencode-go", "openrouter"),
    },
    {
        "brand": "GPT",
        "label": "GPT Pro",
        "tier": "advanced",
        "patterns": (r"^gpt-\d+(?:\.\d+)?(?:-luna)?-pro$",),
        "providers": ("openai", "openai-codex", "opencode-zen", "opencode-go", "openrouter"),
    },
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
_DATE_TAIL = re.compile(r"-\d{4}$")
_VERSION = re.compile(r"\d+(?:[.-]\d+){0,2}")


def model_label(model_id: str | None) -> str:
    """A readable name for one model id: "deepseek-v4.1-flash" -> "DeepSeek V4.1 Flash"."""
    raw = (model_id or "").strip().split("/")[-1]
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
    """Drop a dated build suffix ("-1017", "-0528") so an alias and its snapshot count as the same model."""
    return _DATE_TAIL.sub("", name)


def _hidden(model_id: str | None) -> bool:
    """Ids no owner should ever read: batch rates, moving aliases and dated snapshots."""
    low = (model_id or "").strip().lower()
    return ":batch" in low or low.startswith("~") or "/~" in low


def _version(name: str) -> tuple[int, ...]:
    """The version numbers inside a model name, for preferring the newest one: "gemini-3.8-flash" -> (3, 8)."""
    first = _VERSION.search(name)
    if not first:
        return ()
    return tuple(int(part) for part in re.split(r"[.-]", first.group(0))[:2])


def _provider_rank(slug: str, prefs: tuple[str, ...]) -> int:
    """Where a route sits in a curated row's own preference order; unknown routes come last."""
    key = (slug or "").strip().lower()
    return prefs.index(key) if key in prefs else len(prefs)


def _resolve_curated(
    entry: dict[str, Any], providers: list[dict[str, Any]], install_default: dict[str, Any] | None
) -> tuple[str, str] | None:
    """The provider and model this installation serves for one curated row, or None when it serves none.

    Patterns are tried first (a newer, more specific id earlier in the table wins); inside one pattern the row's
    provider order decides, the installation's own default model wins a tie, then the newest version."""
    wanted = _base_id((install_default or {}).get("model"))
    prefs = tuple(entry["providers"])
    for pattern in entry["patterns"]:
        rx = re.compile(pattern)
        matches: list[tuple[Any, ...]] = []
        for pi, p in enumerate(providers):
            slug = str(p.get("slug") or "")
            rank = _provider_rank(slug, prefs)
            for mi, m in enumerate(p.get("models") or []):
                if not isinstance(m, str) or _hidden(m):
                    continue
                name = _base_id(m)
                if rx.search(name):
                    # Newest version first: (-3, -8) sorts before (-3, -7), so "gemini-3.8" beats "gemini-3.7".
                    # Padded to two parts so "gpt-5.5" (-5, -5) sorts before "gpt-5" (-5, 0).
                    newest = tuple(-v for v in (_version(name) + (0, 0))[:2])
                    matches.append((0 if name == wanted else 1, rank, newest, pi, slug, m))
        if matches:
            best = min(matches)
            return (best[4], best[5])
    return None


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
            if not isinstance(m, str) or _hidden(m):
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
    providers: list[dict[str, Any]], rows: list[dict[str, Any]], allowed_tiers: list[str],
    install_default: dict[str, Any] | None,
) -> str | None:
    """What a new employee starts on: the installation's own default model, then the cheapest model this plan covers.

    The installation's default is the honest answer (it is what the machine is configured for and what its own
    built-in employee runs on) as long as the plan includes its tier. Only then fall back to the cheapest curated
    model the plan allows; never to the most expensive one."""
    hit = _resolve_install_default(providers, install_default)
    if hit:
        slug, model = hit
        tier = next((r["tier"] for r in rows if r["key"] == f"{slug}|{model}"), subscription.classify_model_tier(model))
        if tier in allowed_tiers:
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
    """Decorate Hermes's providers with the curated list, labels, tiers and this plan's access. Pure: no I/O.

    `providers` is settings.catalog's list ({slug, name, models, own}); `plan` is the workspace's plan row; `plans`
    every plan in price order, used to name the cheapest one that unlocks a model; `install_default` is the model
    the installation is configured with ({model, provider}), which a new employee starts on. A locked model stays
    listed with its `locked_reason`: the owner sees what a higher package adds instead of a choice that is silently
    missing. `models` is the curated list; `providers` stays the technical list for the admin screens."""
    plans = plans or []
    allowed_tiers = _plan_tiers(plan)
    rows: list[dict[str, Any]] = []
    for entry in CURATED_MODELS:
        hit = _resolve_curated(entry, providers, install_default)
        if not hit:
            continue
        slug, model = hit
        tier = entry["tier"]
        allowed = tier in allowed_tiers
        unlocked_by = None if allowed else _cheapest_plan(tier, plans)
        rows.append(
            {
                "provider": slug,
                "provider_name": entry["brand"],
                "brand": entry["brand"],
                "model": model,
                "key": f"{slug}|{model}",
                "label": entry["label"],
                "tier": tier,
                "plain": TIER_PLAIN.get(tier, "Seimbang"),
                "allowed": allowed,
                "locked_reason": "" if allowed else (f"Tersedia di paket {unlocked_by}" if unlocked_by else "Belum tersedia di paket mana pun"),
            }
        )

    # The technical list every admin screen already reads: one entry per raw model, labelled and tiered.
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
                    "label": model_label(m),
                    "tier": tier,
                    "plain": TIER_PLAIN.get(tier, "Seimbang"),
                    "allowed": allowed,
                    "locked_reason": "" if allowed else (f"Tersedia di paket {unlocked_by}" if unlocked_by else "Belum tersedia di paket mana pun"),
                }
            )
        decorated.append({**p, "slug": slug, "name": name, "models_info": infos})

    default_model = _default_model(providers, rows, allowed_tiers, install_default)
    plan_id = str((plan or {}).get("id") or "starter")
    return {
        "plan": {
            "id": plan_id,
            "name": str((plan or {}).get("name") or plan_id),
            "allowed_tiers": allowed_tiers,
            "default_model": default_model,
        },
        "default_model": default_model,
        "models": rows,
        "providers": decorated,
    }


async def decorate(
    user_id: str, providers: list[dict[str, Any]], install_default: dict[str, Any] | None = None
) -> dict[str, Any]:
    """The same view for one workspace, read fresh: a plan change shows up on the next request, not in five minutes."""
    plan = await engine.get_plan(user_id)
    plans = await db.q("select id, name, allowed_model_tiers from plans order by sort, id") or []
    return catalog_view(providers, plan, plans, install_default)
