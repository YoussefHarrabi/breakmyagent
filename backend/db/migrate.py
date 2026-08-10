"""Apply numbered SQL migrations with the privileged connection.

    python -m db.migrate

Idempotent. Applied filenames are recorded in schema_migrations, each file runs
in its own transaction, and files are applied in filename order.
"""

import asyncio
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import APP_ROLE, settings  # noqa: E402

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
MAINTENANCE_DATABASE = "postgres"


async def ensure_app_role(conn: asyncpg.Connection, password: str, *, role: str = APP_ROLE) -> None:
    """Create the unprivileged API role.

    NOBYPASSRLS is the whole point. Supabase's postgres role has BYPASSRLS, and
    an API connected as that role would pass every RLS policy while appearing to
    enforce them. The ALTER runs every time so a role created by hand with the
    wrong attributes gets corrected rather than silently trusted.

    The role name is a parameter so the guard can be tested against a throwaway
    role. Roles are cluster wide while databases are not, so a test that mutated
    the real role would reach outside its own database.
    """
    if not role.isidentifier():
        raise ValueError(f"unsafe role name: {role!r}")
    quoted_password = await conn.fetchval("select quote_literal($1::text)", password)
    await conn.execute(
        f"""
        do $$
        begin
            if not exists (select 1 from pg_roles where rolname = '{role}') then
                create role {role};
            end if;
        end
        $$;
        """
    )
    await conn.execute(f"alter role {role} with login password {quoted_password}")

    # BYPASSRLS is set separately, and only when it is actually wrong.
    #
    # Changing that attribute requires a true Postgres superuser, and managed
    # hosts do not hand one out: Neon's own documentation says you cannot
    # connect as the superuser account at all. A role created by plain SQL on
    # such a host is NOBYPASSRLS already, because that is the Postgres default
    # and SQL created roles inherit none of the platform's elevated membership.
    # Running the ALTER unconditionally would therefore fail on the very hosts
    # where the attribute was already correct.
    #
    # This is safe to make conditional because the ALTER was never what
    # guaranteed anything. The check below is, and it runs either way.
    if await conn.fetchval("select rolbypassrls from pg_roles where rolname = $1", role):
        await conn.execute(f"alter role {role} with nobypassrls")

    bypasses = await conn.fetchval("select rolbypassrls from pg_roles where rolname = $1", role)
    if bypasses:
        raise RuntimeError(
            f"{role} still has BYPASSRLS. Layer 2 would be a no operation. Refusing to continue."
        )


async def ensure_database(admin_url: str, *, quiet: bool = False) -> bool:
    """Create the target database if it does not exist. Returns True if created.

    Connects to the maintenance database on the same server, which always
    exists. Makes the command line path a single command against an empty
    server rather than one that assumes somebody ran createdb first.
    """
    parts = urlsplit(admin_url)
    target = parts.path.lstrip("/")
    if not target:
        raise RuntimeError(f"no database named in ADMIN_DATABASE_URL: {admin_url!r}")
    if target == MAINTENANCE_DATABASE:
        return False

    maintenance_url = urlunsplit(
        (parts.scheme, parts.netloc, f"/{MAINTENANCE_DATABASE}", parts.query, parts.fragment)
    )
    try:
        conn = await asyncpg.connect(maintenance_url)
    except (asyncpg.InvalidCatalogNameError, asyncpg.InsufficientPrivilegeError):
        # A managed host creates the database for you and need not expose a
        # maintenance database at all: Neon's default is `neondb` and there may
        # be no `postgres` to connect to. Nothing is silently skipped by giving
        # up here, because the caller connects to the target itself moments
        # later and fails with a clear message if it does not exist.
        if not quiet:
            print(f"no {MAINTENANCE_DATABASE} database reachable, assuming {target} already exists")
        return False
    try:
        exists = await conn.fetchval("select 1 from pg_database where datname = $1", target)
        if exists:
            return False
        await conn.execute(f'create database "{target}"')
        if not quiet:
            print(f"created database {target}")
        return True
    finally:
        await conn.close()


async def apply_migrations(admin_url: str, *, app_password: str, quiet: bool = False) -> list[str]:
    """Bring admin_url up to date. Returns the filenames applied by this call."""
    conn = await asyncpg.connect(admin_url)
    applied_now: list[str] = []
    try:
        await ensure_app_role(conn, app_password)
        await conn.execute(
            """
            create table if not exists schema_migrations (
                filename   text primary key,
                applied_at timestamptz not null default now()
            )
            """
        )
        already = {row["filename"] for row in await conn.fetch("select filename from schema_migrations")}

        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            if path.name in already:
                if not quiet:
                    print(f"skip  {path.name}")
                continue
            if not quiet:
                print(f"apply {path.name}")
            async with conn.transaction():
                await conn.execute(path.read_text(encoding="utf-8"))
                await conn.execute("insert into schema_migrations (filename) values ($1)", path.name)
            applied_now.append(path.name)
    finally:
        await conn.close()
    return applied_now


async def main() -> None:
    await ensure_database(settings.admin_database_url)
    await apply_migrations(settings.admin_database_url, app_password=settings.app_db_password)
    print("migrations up to date")


if __name__ == "__main__":
    asyncio.run(main())
