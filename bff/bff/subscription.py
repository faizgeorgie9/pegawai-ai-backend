"""Sprint 7: Subscription Package Framework — seat/bot quotas, credit %, model tier access, and VPS storage monitoring."""
import asyncio
import re
import shutil
from pathlib import Path
from typing import Any

from . import cache, config, costs, db, engine
from .errors import ApiError

_STORAGE_CACHE = cache.TTLCache(max_entries=128, default_ttl=30.0)


def invalidate_storage(user_id: str | None = None) -> None:
    if user_id:
        _STORAGE_CACHE.invalidate_matching(lambda k: isinstance(k, tuple) and k[0] == user_id)
    else:
        _STORAGE_CACHE.clear()

DEFAULT_TIER_RULES: dict[str, dict[str, Any]] = {
    "starter": {
        "max_seats": 2,
        "allowed_model_tiers": ["fast"],
        "storage_quota_bytes": 512 * 1024 * 1024,  # 512 MB
    },
    "pro": {
        "max_seats": 10,
        "allowed_model_tiers": ["fast", "balanced"],
        "storage_quota_bytes": 5 * 1024 * 1024 * 1024,  # 5 GB
    },
    "bisnis": {
        "max_seats": 50,
        "allowed_model_tiers": ["fast", "balanced", "advanced", "multimodal"],
        "storage_quota_bytes": 25 * 1024 * 1024 * 1024,  # 25 GB
    },
}

_ADVANCED_HINTS = ("opus", "o1", "o3", "r1", "reasoner", "thinking", "gpt-5-pro", "claude-4-opus", "gemini-2.5-pro")
_FAST_HINTS = ("flash", "mini", "haiku", "nano", "lite", "small", "fast", "8b", "7b")
_TOKEN_SPLIT = re.compile(r"[-_/.]+")


def _mentions(model: str, hints: tuple[str, ...]) -> bool:
    """A hint names a word of the id, not a fragment of the vendor's name ("mini" inside "gemini-4-argon").

    Multi-part hints ("gpt-5-pro") stay substrings: they describe a versioned family, not a single word."""
    words = set(_TOKEN_SPLIT.split(model))
    return any((h in model) if ("-" in h or "." in h) else (h in words) for h in hints)


def classify_model_tier(model_id: str | None) -> str:
    """Map an LLM model identifier to a subscription tier: fast | balanced | advanced."""
    m = (model_id or "").strip().lower()
    if not m:
        return "fast"
    if _mentions(m, _ADVANCED_HINTS):
        return "advanced"
    if _mentions(m, _FAST_HINTS):
        return "fast"
    return "balanced"


def plan_limits(plan: dict[str, Any]) -> dict[str, Any]:
    """Return normalized subscription limits for a plan row (with safe fallbacks before migration)."""
    pid = str(plan.get("id") or "starter").lower()
    defaults = DEFAULT_TIER_RULES.get(pid, DEFAULT_TIER_RULES["starter"])
    tiers = plan.get("allowed_model_tiers")
    if not isinstance(tiers, (list, tuple)) or not tiers:
        tiers = list(defaults["allowed_model_tiers"])
    else:
        tiers = [str(t).strip().lower() for t in tiers if str(t).strip()]
    max_seats = int(plan.get("max_seats") or defaults["max_seats"])
    storage_quota = int(plan.get("storage_quota_bytes") or defaults["storage_quota_bytes"])
    return {
        "max_bots": int(plan.get("max_bots") or 3),
        "max_groups": int(plan.get("max_groups") or 1),
        "max_seats": max_seats,
        "monthly_tokens": int(plan.get("monthly_tokens") or 0),
        "allowed_model_tiers": tiers,
        "storage_quota_bytes": storage_quota,
    }


def check_model_tier(plan: dict[str, Any], model_id: str | None) -> None:
    """Enforce subscription model access control; raises 402 if the model tier exceeds the active plan."""
    if not model_id or not str(model_id).strip():
        return
    limits = plan_limits(plan)
    tier = classify_model_tier(model_id)
    allowed = limits["allowed_model_tiers"]
    if tier not in allowed:
        raise ApiError(
            402,
            f"Model '{model_id}' (tier {tier}) tidak tersedia di paket {plan.get('name') or plan.get('id')}. "
            "Naikkan paket Anda untuk menggunakan model ini.",
            upgrade=True,
            required_tier=tier,
            allowed_tiers=allowed,
        )


def check_seat_quota(plan: dict[str, Any], current_seats: int) -> None:
    """Enforce maximum human seats per subscription tier."""
    limits = plan_limits(plan)
    if current_seats >= limits["max_seats"]:
        raise ApiError(
            402,
            f"Batas kursi pengguna ({limits['max_seats']}) di paket {plan.get('name') or plan.get('id')} telah tercapai.",
            upgrade=True,
        )


def compute_credit_percent(
    tokens_used: int,
    monthly_tokens: int | None,
    cost_percent: float | None = None,
) -> float:
    """Return credit usage as a clean 0.0–100.0 percentage."""
    if cost_percent is not None:
        return round(min(100.0, max(0.0, float(cost_percent))), 1)
    if not monthly_tokens or monthly_tokens <= 0:
        return 0.0
    pct = (max(0, int(tokens_used)) / float(monthly_tokens)) * 100.0
    return round(min(100.0, max(0.0, pct)), 1)


async def workspace_storage(user_id: str, storage_quota_bytes: int | None = None) -> dict[str, Any]:
    """Compute workspace storage (artifacts + KB) against plan quota and live VPS disk capacity (30s TTL cache)."""
    cache_key = (user_id, storage_quota_bytes)
    cached = _STORAGE_CACHE.get(cache_key)
    if cached is not None:
        return dict(cached)
    art_row, kb_row = await asyncio.gather(
        db.q1("SELECT coalesce(sum(bytes), 0)::bigint AS n FROM artifacts WHERE user_id = %s", user_id),
        db.q1(
            "SELECT coalesce(sum(coalesce(octet_length(f.data), k.size_bytes, k.chars, 0)), 0)::bigint AS n "
            "FROM kb_items k LEFT JOIN kb_files f ON f.item_id = k.id WHERE k.user_id = %s",
            user_id,
        ),
    )
    art_bytes = int((art_row or {}).get("n") or 0)
    kb_bytes = int((kb_row or {}).get("n") or 0)
    used_bytes = art_bytes + kb_bytes

    probe_dir = Path(config.BFF_ARTIFACT_DIR)
    if not probe_dir.exists():
        probe_dir = Path(config.ROOT)
    disk = shutil.disk_usage(probe_dir)
    vps_total = int(disk.total)
    vps_free = int(disk.free)

    quota = int(storage_quota_bytes) if storage_quota_bytes and storage_quota_bytes > 0 else vps_total
    effective_quota = min(quota, vps_total) if vps_total > 0 else quota
    pct = round(min(100.0, (used_bytes / float(effective_quota)) * 100.0), 1) if effective_quota > 0 else 0.0
    result = {
        "used_bytes": used_bytes,
        "artifacts_bytes": art_bytes,
        "kb_bytes": kb_bytes,
        "quota_bytes": effective_quota,
        "percent": pct,
        "vps_total_bytes": vps_total,
        "vps_free_bytes": vps_free,
    }
    _STORAGE_CACHE.set(cache_key, result)
    return dict(result)


async def workspace_seats(tenant_id: str) -> int:
    """Active people who work in this tenant's workspace (the owner included), never every account on the server."""
    ws_id = ((await db.q1("SELECT id FROM workspaces WHERE tenant_user_id = %s", tenant_id)) or {}).get("id")
    if ws_id:
        row = await db.q1("SELECT count(*)::int AS n FROM users WHERE workspace_id = %s AND is_active", ws_id)
    else:  # an installation without the membership row yet: the tenant is the only member
        row = await db.q1("SELECT count(*)::int AS n FROM users WHERE id = %s AND is_active", tenant_id)
    return int((row or {}).get("n") or 1)


async def subscription_status(user_id: str) -> dict[str, Any]:
    """Complete Subscription Package status payload for BE enforcement and FE indicators."""
    plan = await engine.get_plan(user_id)
    limits = plan_limits(plan)
    nb_row, ng_row, seats_used, tokens, month, storage = await asyncio.gather(
        db.q1("SELECT count(*)::int AS n FROM bots WHERE user_id = %s AND deleted_at IS NULL", user_id),
        db.q1("SELECT count(*)::int AS n FROM groups WHERE user_id = %s AND deleted_at IS NULL", user_id),
        workspace_seats(user_id),
        engine.tokens_month(user_id),
        costs.month(user_id, plan.get("monthly_usd")),
        workspace_storage(user_id, limits["storage_quota_bytes"]),
    )
    bots_used = int((nb_row or {}).get("n") or 0)
    groups_used = int((ng_row or {}).get("n") or 0)
    credit_pct = compute_credit_percent(tokens, limits["monthly_tokens"], month.get("percent"))

    return {
        "plan": {"id": plan["id"], "name": plan["name"]},
        "bots": {"used": bots_used, "limit": limits["max_bots"]},
        "groups": {"used": groups_used, "limit": limits["max_groups"]},
        "seats": {"used": seats_used, "limit": limits["max_seats"]},
        "credit": {
            "percent": credit_pct,
            "tokens_month": tokens,
            "monthly_tokens": limits["monthly_tokens"],
            "cost": month.get("cost"),
            "limit": month.get("limit"),
            "state": month.get("state"),
        },
        "models": {
            "allowed_tiers": limits["allowed_model_tiers"],
        },
        "storage": storage,
    }
