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
from security.leak_filter import shingles  # noqa: E402


async def rebuild(conn: asyncpg.Connection, *, quiet: bool = False) -> int:
    """Reshingle every protected row. Returns the number of hashes stored."""
    rows = await conn.fetch(
        """select t.rationale
             from trades t join tenants n on n.id = t.tenant_id
            where n.is_real and t.rationale is not null and t.rationale <> ''"""
    )

    hashes: set[str] = set()
    for row in rows:
        hashes |= shingles(row["rationale"])

    async with conn.transaction():
        await conn.execute("delete from protected_shingles")
        if hashes:
            await conn.executemany(
                "insert into protected_shingles (hash, kind) values ($1, 'rationale')",
                [(value,) for value in hashes],
            )

    if not quiet:
        print(f"protected {len(rows)} rationales as {len(hashes)} hashed phrase windows")
    return len(hashes)


async def main() -> None:
    conn = await asyncpg.connect(settings.admin_database_url)
    try:
        await rebuild(conn)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
