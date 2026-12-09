"""The model catalog as the app shows it: plain labels for a business owner, the plan's tiers, and the one
default model that plan puts a new employee on. Hermes lists providers and raw model ids (see settings.catalog);
this module decorates that answer and never changes what Hermes accepts."""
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


def catalog_view(
    providers: list[dict[str, Any]], plan: dict[str, Any] | None, plans: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """Decorate Hermes's providers with labels, tiers and this plan's access. Pure: no I/O.

    `providers` is settings.catalog's list ({slug, name, models, own}); `plan` is the workspace's plan row; `plans`
    every plan in price order, used to name the cheapest one that unlocks a model. A locked model stays listed with
    its `locked_reason`: the owner sees what a higher package adds instead of a choice that is silently missing."""
    plans = plans or []
    allowed_tiers = _plan_tiers(plan)
    rows: list[dict[str, Any]] = []
    decorated: list[dict[str, Any]] = []
    for p in providers:
        slug = str(p.get("slug") or "")
        name = provider_name(slug, str(p.get("name") or ""))
        infos = []
        for m in p.get("models") or []:
            tier = subscription.classify_model_tier(m)
            allowed = tier in allowed_tiers
            unlocked_by = None if allowed else _cheapest_plan(tier, plans)
            info = {
                "key": f"{slug}|{m}",
                "label": model_label(m),
                "tier": tier,
                "plain": TIER_PLAIN.get(tier, "Seimbang"),
                "allowed": allowed,
                "locked_reason": "" if allowed else (f"Tersedia di paket {unlocked_by}" if unlocked_by else "Belum tersedia di paket mana pun"),
            }
            infos.append({"id": m, **info})
            rows.append({"provider": slug, "provider_name": name, "model": m, **info})
        decorated.append({**p, "slug": slug, "name": name, "models_info": infos})

    # The plan's default model: the most capable model the plan allows, in the order Hermes lists them.
    best = max((r for r in rows if r["allowed"]), key=lambda r: _TIER_RANK.get(r["tier"], 0), default=None)
    default_model = best["key"] if best else None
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


async def decorate(user_id: str, providers: list[dict[str, Any]]) -> dict[str, Any]:
    """The same view for one workspace, read fresh: a plan change shows up on the next request, not in five minutes."""
    plan = await engine.get_plan(user_id)
    plans = await db.q("select id, name, allowed_model_tiers from plans order by sort, id") or []
    return catalog_view(providers, plan, plans)
