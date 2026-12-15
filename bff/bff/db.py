import asyncio
import gc
import logging
import time
import weakref
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from . import cache, config

log = logging.getLogger("bff.db")

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"
pool: AsyncConnectionPool | None = None

# A connection used in the last CHECK_AFTER seconds is handed out as is; one idle longer is pinged first. Busy
# traffic pays no extra round trip (the old check on every checkout doubled each query to the far database), and a
# socket the server or a proxy dropped while idle is still replaced before a write runs on it.
CHECK_AFTER = 30.0
_last_used: "weakref.WeakKeyDictionary[psycopg.AsyncConnection, float]" = weakref.WeakKeyDictionary()


async def _check_if_idle(conn: psycopg.AsyncConnection) -> None:
    if time.monotonic() - _last_used.get(conn, 0.0) > CHECK_AFTER:
        await AsyncConnectionPool.check_connection(conn)


async def _stamp(conn: psycopg.AsyncConnection) -> None:
    _last_used[conn] = time.monotonic()


async def open_pool() -> None:
    global pool
    pool = AsyncConnectionPool(
        config.DATABASE_URL,
        min_size=4,
        max_size=max(config.DB_POOL_MAX_SIZE, 20),
        open=False,
        max_idle=300,
        max_lifetime=1800,
        timeout=10.0,
        check=_check_if_idle,
        reset=_stamp,
        kwargs={
            "row_factory": dict_row,
            "autocommit": True,
            "connect_timeout": 5,
            "options": f"-c statement_timeout={config.DB_STATEMENT_TIMEOUT_MS}",
            "keepalives": 1,
            "keepalives_idle": 60,
            "keepalives_interval": 10,
            "keepalives_count": 5,
        },
    )
    await pool.open(wait=True, timeout=10)
    await migrate()


async def close_pool() -> None:
    if pool:
        await pool.close()


async def migrate() -> None:
    await ex("create table if not exists schema_migrations (name text primary key, applied_at timestamptz default now())")
    done = {r["name"] for r in await q("select name from schema_migrations")}
    for f in sorted(MIGRATIONS.glob("*.sql")):
        if f.name in done:
            continue
        async with pool.connection() as c:
            async with c.transaction():
                await c.execute(f.read_text(encoding="utf-8"))
                await c.execute("insert into schema_migrations (name) values (%s)", (f.name,))


async def q(sql: str, *params) -> list[dict]:
    """One statement. A read on a connection that broke under it is retried once; a write never is: with autocommit
    it may already be committed when the error arrives, and a replay would apply it twice."""
    retryable = sql.lstrip()[:6].lower() == "select"
    for attempt in range(2):
        async with pool.connection() as c:
            try:
                cur = await c.execute(sql, params)
                return await cur.fetchall() if cur.description else []
            except psycopg.OperationalError:
                await c.close()
                if attempt == 1 or not retryable:
                    raise
    return []


async def q1(sql: str, *params) -> dict | None:
    rows = await q(sql, *params)
    return rows[0] if rows else None


async def ex(sql: str, *params) -> None:
    async with pool.connection() as c:
        await c.execute(sql, params)


async def ping() -> bool:
    try:
        await asyncio.wait_for(q("select 1"), 4)
        return True
    except Exception:
        return False


async def run_idle_maintenance(*, prune_old_events: bool = False) -> None:
    """Prune expired ephemeral rows and stale in-memory cache entries to keep RAM & DB lean."""
    for sql in (
        "delete from oauth_states where expires_at < now()",
        "delete from external_group_pairings where expires_at < now()",
        "delete from telegram_pairings where status = 'pending' and expires_at < now()",
    ):
        try:
            await ex(sql)
        except Exception:
            pass
    if prune_old_events:
        try:
            await ex("delete from run_events where created_at < now() - interval '90 days'")
        except Exception:
            pass
    cache.prune_all()
    gc.collect()


async def cleanup_loop() -> None:
    """Hourly lightweight maintenance (expired auth/pairing rows, cache prune, GC) + daily 90-day event retention."""
    tick = 0
    while True:
        await run_idle_maintenance(prune_old_events=(tick % 24 == 0))
        tick += 1
        await asyncio.sleep(3600)
