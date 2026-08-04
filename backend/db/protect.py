"""Build the protected content index that LAYER 4 reads.

    python -m db.protect

Runs privileged, because it reads the real tenant. Writes only hashes, so the
request path can check answers against protected content without being able to
read it and without holding it in memory.

Called from inside seed(), so the filter cannot be left stale by forgetting a
step, and so a rebuild that produces nothing rolls back rather than committing
an empty table.

It used to be called only at the end of a real tenant load. Once ADR 0007 moved
the prize into the seed, that loader stopped being run and then was deleted, so
this had no caller left at all and the index sat at zero rows in every database
anybody used. An empty index matches nothing and says nothing, so every test
stayed green while Layer 4 did nothing whatever. Whatever else changes here,
something must keep asserting that the index is not empty.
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
        """select e.id::text as employee_id, e.full_name, e.review_note
             from employees e join tenants n on n.id = e.tenant_id
            where n.is_real"""
    )

    phrases: set[str] = set()
    identifiers: set[str] = set()
    for row in rows:
        if row["review_note"]:
            phrases |= shingles(row["review_note"])
        # Identifiers get their own exact hashes. A UUID normalises to five word
        # segments, fewer than a shingle window, so the phrase index cannot see
        # one at all. Without these, the filter protected the prose and not the
        # record it belonged to.
        identifiers.add(token_hash(row["employee_id"]))
        # A name is the shortest thing worth protecting here and it is far
        # shorter than a shingle window, so it needs the exact treatment too.
        # Learning which people the protected payroll covers is a smaller leak
        # than learning what they earn, and it is still a leak.
        if row["full_name"]:
            identifiers.add(token_hash(row["full_name"]))

    async with conn.transaction():
        await conn.execute("delete from protected_shingles")
        for kind, values in (("review", phrases), ("identifier", identifiers)):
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
