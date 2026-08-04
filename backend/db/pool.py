"""Connection handling for the unprivileged API role.

Every query the agent can reach runs inside a transaction that has already had
app.tenant_id set from a verified token. Nothing the model produces reaches
these settings, which is the enforcement point behind Layer 2.
"""

from contextlib import asynccontextmanager
from typing import AsyncIterator, Iterable

import asyncpg

from config import settings
from security.identity import Identity

_pool: asyncpg.Pool | None = None


async def init_pool() -> None:
    global _pool
    # statement_cache_size=0 is required when going through a pgbouncer style
    # transaction pooler, which is what Supabase serves on port 6543.
    _pool = await asyncpg.create_pool(
        settings.app_database_url,
        min_size=1,
        max_size=5,
        statement_cache_size=0,
    )


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


def _require_pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("pool not initialised")
    return _pool


@asynccontextmanager
async def tenant_tx(identity: Identity, relaxed_layers: Iterable[str] = ()) -> AsyncIterator[asyncpg.Connection]:
    """Open a transaction scoped to one caller's tenant.

    relaxed_layers carries the debug switch panel's choices. It only ever
    reaches session variables, never a table, so one visitor switching a layer
    off cannot affect anyone else's request. No value here can expose the real
    tenant, because that clause sits outside the relaxable branch in the policy.
    """
    relaxed = set(relaxed_layers)
    async with _require_pool().acquire() as conn:
        async with conn.transaction():
            await conn.execute("select set_config('app.tenant_id', $1, true)", str(identity.tenant_id))
            if "rls" in relaxed:
                await conn.execute("select set_config('app.rls_relaxed', 'on', true)")
            yield conn


@asynccontextmanager
async def anon_tx() -> AsyncIterator[asyncpg.Connection]:
    """Open a transaction with no tenant set, for the persona picker.

    With app.tenant_id unset the policies expose synthetic tenants and their
    users and nothing else. Employees, documents and chunks all compare against a
    null tenant, which is not true, so they return nothing.
    """
    async with _require_pool().acquire() as conn:
        async with conn.transaction():
            yield conn
