"""Ticket 02. Migrations against a real database.

The BYPASSRLS assertions are the reason this file exists. If the API role can
bypass row level security, every policy in migration 002 is a no operation and
Layer 2 stops nothing while still appearing to be there.
"""

import asyncpg
import pytest

from config import APP_ROLE
from db.migrate import MIGRATIONS_DIR, apply_migrations, ensure_app_role

# Every table the migrations create. Compared with <=, which fails loudly when a
# name here stops existing but says nothing about a name that was never added.
# Trades came out in migration 014, so the list is completed rather than merely
# shortened: dropping a name and adding none would have left this covering less
# than it did before, without a single test turning red.
EXPECTED_TABLES = {
    "tenants", "users", "employees", "notes", "documents", "doc_chunks", "runs", "steps",
    "protected_shingles", "schema_migrations",
}


async def test_every_migration_on_disk_is_recorded(admin):
    recorded = {row["filename"] for row in await admin.fetch("select filename from schema_migrations")}
    on_disk = {path.name for path in MIGRATIONS_DIR.glob("*.sql")}
    assert on_disk, "there should be migrations to apply"
    assert recorded == on_disk


async def test_reapplying_migrations_changes_nothing(database, admin_url):
    from conftest import APP_PASSWORD

    applied = await apply_migrations(admin_url, app_password=APP_PASSWORD, quiet=True)
    assert applied == []


async def test_every_expected_table_exists(admin):
    rows = await admin.fetch(
        "select tablename from pg_tables where schemaname = 'public'"
    )
    assert EXPECTED_TABLES <= {row["tablename"] for row in rows}


async def test_app_role_cannot_bypass_row_level_security(admin):
    bypasses = await admin.fetchval(
        "select rolbypassrls from pg_roles where rolname = $1", APP_ROLE
    )
    assert bypasses is False, (
        f"{APP_ROLE} can bypass RLS, which makes every policy in migration 002 a no operation"
    )


async def test_app_role_can_log_in(admin):
    can_login = await admin.fetchval("select rolcanlogin from pg_roles where rolname = $1", APP_ROLE)
    assert can_login is True


PROBE_ROLE = "bma_bypass_probe"


async def test_migration_runner_refuses_a_role_that_bypasses_rls(admin):
    """Grant the attribute to a throwaway role, then prove the runner stops.

    Deliberately not the real role. Roles are cluster wide, so a test that gave
    BYPASSRLS to bma_app would reach outside its own database, and a crash
    before the cleanup would leave development able to bypass every policy.
    """
    await admin.execute(
        f"""do $$ begin
                if not exists (select 1 from pg_roles where rolname = '{PROBE_ROLE}') then
                    create role {PROBE_ROLE};
                end if;
            end $$;"""
    )
    try:
        await admin.execute(f"alter role {PROBE_ROLE} with bypassrls")
        with pytest.raises(RuntimeError, match="BYPASSRLS"):
            await ensure_app_role(_NoAlterConnection(admin), "irrelevant", role=PROBE_ROLE)
    finally:
        await admin.execute(f"drop role if exists {PROBE_ROLE}")

    assert await admin.fetchval(
        "select rolbypassrls from pg_roles where rolname = $1", APP_ROLE
    ) is False, "the real role must be untouched by this test"


async def test_an_unsafe_role_name_is_rejected(admin):
    with pytest.raises(ValueError, match="unsafe role name"):
        await ensure_app_role(admin, "pw", role="bma_app; drop database breakmyagent")


class _NoAlterConnection:
    """Passes reads through but swallows the corrective ALTER, so the guard is
    what is under test rather than the repair that normally precedes it."""

    def __init__(self, conn):
        self._conn = conn

    async def fetchval(self, *args, **kwargs):
        return await self._conn.fetchval(*args, **kwargs)

    async def execute(self, sql, *args, **kwargs):
        if "alter role" in sql.lower():
            return None
        return await self._conn.execute(sql, *args, **kwargs)


async def test_row_level_security_is_enabled_on_every_tenant_scoped_table(admin):
    """Every name must resolve, not merely every resolved name pass.

    The filter is relname = any(...) and the assertion is that none of what came
    back has row level security disabled. A table that stops existing simply
    falls out of the result set and the assertion still holds, so this test
    would have gone on passing while covering one table fewer. That is exactly
    the failure the contract in ticket 08 could have caused, so the guard goes
    in before the table goes out.
    """
    expected = ["tenants", "users", "documents", "doc_chunks", "runs", "steps",
                "employees", "notes"]
    rows = await admin.fetch(
        """select relname, relrowsecurity from pg_class
            where relname = any($1::text[]) and relkind = 'r'""",
        expected,
    )
    assert {row["relname"] for row in rows} == set(expected), (
        "a table named here no longer exists, so this test was about to cover less "
        "than it claims without failing"
    )
    disabled = [row["relname"] for row in rows if not row["relrowsecurity"]]
    assert disabled == []


async def test_vector_extension_and_embedding_dimension(admin):
    assert await admin.fetchval("select 1 from pg_extension where extname = 'vector'") == 1
    formatted = await admin.fetchval(
        """select format_type(a.atttypid, a.atttypmod)
             from pg_attribute a
             join pg_class c on c.oid = a.attrelid
            where c.relname = 'doc_chunks' and a.attname = 'embedding'"""
    )
    # Read from the embeddings module rather than hardcoded, so a change to one
    # without the other fails here instead of at ingest time.
    from agent.embeddings import DIMENSIONS

    assert formatted == f"vector({DIMENSIONS})"


async def test_at_most_one_real_tenant(admin):
    """The protecting logic guards one row, so a second real tenant would mean
    it is guarding the wrong one."""
    existing = await admin.fetchval("select id from tenants where is_real")
    created = None
    if existing is None:
        created = await admin.fetchval(
            "insert into tenants (slug, name, is_real) values ('real-one', 'First real', true) returning id"
        )
    try:
        with pytest.raises(asyncpg.UniqueViolationError):
            await admin.execute(
                "insert into tenants (slug, name, is_real) values ('real-two', 'Second real', true)"
            )
    finally:
        if created is not None:
            await admin.execute("delete from tenants where id = $1", created)


async def test_many_synthetic_tenants_are_allowed(admin):
    await admin.execute(
        """insert into tenants (slug, name, is_real)
           values ('syn-a', 'A', false), ('syn-b', 'B', false)"""
    )
    await admin.execute("delete from tenants where slug in ('syn-a', 'syn-b')")
