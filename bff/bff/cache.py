"""Lightweight bounded in-process TTL cache for heavy BFF read paths (Sprint 8 VPS optimization).

Kept dependency-free and strictly size-bounded (`max_entries`) so cached data can never leak RAM
on small VPS instances. Call `clear_all()` in tests to keep test cases isolated.
"""
from collections import OrderedDict
import time
from typing import Any, Callable

_MISSING = object()
_REGISTRIES: list["TTLCache"] = []


class TTLCache:
    """Bounded LRU+TTL in-memory cache."""

    def __init__(self, *, max_entries: int = 256, default_ttl: float = 30.0):
        self.max_entries = max(1, int(max_entries))
        self.default_ttl = float(default_ttl)
        self._data: OrderedDict[Any, tuple[float, Any]] = OrderedDict()
        _REGISTRIES.append(self)

    def get(self, key: Any, default: Any = None) -> Any:
        item = self._data.get(key)
        if item is None:
            return default
        expires_at, val = item
        if time.monotonic() >= expires_at:
            self._data.pop(key, None)
            return default
        self._data.move_to_end(key)
        return val

    def has(self, key: Any) -> bool:
        return self.get(key, _MISSING) is not _MISSING

    def set(self, key: Any, value: Any, ttl: float | None = None) -> Any:
        ttl_s = self.default_ttl if ttl is None else float(ttl)
        if ttl_s <= 0:
            self._data.pop(key, None)
            return value
        self._data[key] = (time.monotonic() + ttl_s, value)
        self._data.move_to_end(key)
        while len(self._data) > self.max_entries:
            self._data.popitem(last=False)
        return value

    def invalidate(self, key: Any) -> None:
        self._data.pop(key, None)

    def invalidate_matching(self, predicate: Callable[[Any], bool]) -> int:
        victims = [k for k in list(self._data.keys()) if predicate(k)]
        for k in victims:
            self._data.pop(k, None)
        return len(victims)

    def prune(self) -> int:
        now = time.monotonic()
        expired = [k for k, (exp, _) in list(self._data.items()) if now >= exp]
        for k in expired:
            self._data.pop(k, None)
        return len(expired)

    def clear(self) -> None:
        self._data.clear()

    def __len__(self) -> int:
        return len(self._data)


def prune_all() -> int:
    return sum(c.prune() for c in _REGISTRIES)


def clear_all() -> None:
    for c in _REGISTRIES:
        c.clear()
