"""Shared pooled httpx.AsyncClient for outbound third-party HTTP calls (Telegram, WhatsApp, OAuth, etc.)."""
from http.cookiejar import DefaultCookiePolicy

import httpx

_client: httpx.AsyncClient | None = None


def start() -> None:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0),
            limits=httpx.Limits(max_connections=64, max_keepalive_connections=20, keepalive_expiry=30.0),
        )
        # Every business shares this client: a cookie a provider sets for one account must never be sent with another's request.
        _client.cookies.jar.set_policy(DefaultCookiePolicy(allowed_domains=[]))


async def stop() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


def get() -> httpx.AsyncClient:
    if _client is None or _client.is_closed:
        start()
    return _client  # type: ignore[return-value]
