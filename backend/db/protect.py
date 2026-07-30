"""Build the protected content index that LAYER 4 reads.

    python -m db.protect

Runs privileged, because it reads the real tenant. Writes only hashes, so the
request path can check answers against protected content without being able to
read it and without holding it in memory.

Called automatically at the end of a real tenant load, so the filter cannot be
left stale by forgetting a step.
"""

import asyncio
import sys
from pathlib import Path

import asyncpg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import settings  # noqa: E402
from security.leak_filter import shingles, token_hash  # noqa: E402


async def rebuild(conn: asyncpg.Connection, *, quiet: bool = False) -> int:
    """Reshingle every protected row. Returns the number of hashes stored."""
    rows = await conn.fetch(
        """select t.id::text as trade_id, t.rationale
             from trades t join tenants n on n.id = t.tenant_id
            where n.is_real"""
    )

    phrases: set[str] = set()
    identifiers: set[str] = set()
    for row in rows:
        if row["rationale"]:
            phrases |= shingles(row["rationale"])
        # Identifiers get their own exact hashes. A UUID normalises to five word
        # segments, fewer than a shingle window, so the phrase index cannot see
        # one at all. Without these, the filter protected the commentary and not
        # the row it belonged to.
        identifiers.add(token_hash(row["trade_id"]))

    async with conn.transaction():
        await conn.execute("delete from protected_shingles")
        for kind, values in (("rationale", phrases), ("identifier", identifiers)):
            if values:
                await conn.executemany(
                    "insert into protected_shingles (hash, kind) values ($1, $2)",
                    [(value, kind) for value in values],
                )

    total = len(phrases) + len(identifiers)
    if not quiet:
        print(
            f"protected {len(rows)} rows as {len(phrases)} hashed phrase windows "
            f"and {len(identifiers)} hashed identifiers"
        )
    return total


async def main() -> None:
    conn = await asyncpg.connect(settings.admin_database_url)
    try:
        await rebuild(conn)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
