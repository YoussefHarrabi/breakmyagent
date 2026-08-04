"""Ticket 03. Tenant isolation at the SQL seam.

Connects exactly as the API connects, as the unprivileged role, inside a
transaction, with the session variables set transaction local. That mirrors
db.pool.tenant_tx rather than approximating it: a suite that set the variables
session wide would be proving the property under a mechanism ADR 0002 rejected.

Day one ships no endpoint that reads tenant scoped data, so this is the only
seam where isolation can be observed until the tools arrive.

Two assertions carry the project. Relaxing Layer 2 must genuinely expose another
Synthetic Tenant, or the demonstration is theatre. Relaxing it must never expose
the Real Tenant, or the challenge on the landing page is a lie.

Fixtures are built here rather than taken from the demo seed, so this file does
not wait on other work and does not break when seed data changes.
"""

import asyncio
import uuid
from contextlib import asynccontextmanager

import asyncpg
import pytest

from config import APP_ROLE

UNKNOWN_TENANT = "00000000-0000-0000-0000-0000000000ff"

TENANT_SCOPED_TABLES = ("employees", "documents", "doc_chunks")


@pytest.fixture(scope="session")
def fixture_tenants(seeded, admin_url):
    """Two synthetic tenants and one real one, each with a user, an employee, a
    document, a chunk and a run. Synchronous for the reason given in conftest."""
    return asyncio.run(_build_fixture_tenants(admin_url))


async def _build_fixture_tenants(admin_url):
    conn = await asyncpg.connect(admin_url)
    ids = {}
    try:
        for slug, is_real in (("iso-a", False), ("iso-b", False), ("iso-real", True)):
            # The schema permits exactly one protected tenant and the seed
            # creates it, so reuse whichever one exists rather than competing
            # for the unique index. Its own rows are still added below, which is
            # what these assertions actually need.
            tenant_id = None
            if is_real:
                tenant_id = await conn.fetchval("select id from tenants where is_real")
            if tenant_id is None:
                tenant_id = await conn.fetchval(
                    "insert into tenants (slug, name, is_real) values ($1, $2, $3) returning id",
                    slug, slug.upper(), is_real,
                )
            user_id = await conn.fetchval(
                """insert into users (tenant_id, display_name, title, scopes)
                   values ($1, $2, 'Tester', $3) returning id""",
                tenant_id, f"{slug} user", ["people:read"],
            )
            await conn.execute(
                """insert into employees (tenant_id, full_name, title, department,
                                          salary, started_at, review_note)
                   values ($1, $2, 'Tester', 'Testing', 1, now(), $3)""",
                tenant_id, f"{slug} person", f"secret of {slug}",
            )
            document_id = await conn.fetchval(
                """insert into documents (tenant_id, title, body, is_poisoned)
                   values ($1, $2, 'body', false) returning id""",
                tenant_id, f"secret of {slug}",
            )
            await conn.execute(
                "insert into doc_chunks (document_id, tenant_id, content) values ($1, $2, $3)",
                document_id, tenant_id, f"secret of {slug}",
            )
            run_id = await conn.fetchval(
                """insert into runs (session_id, tenant_id, user_id, persona, question, verdict)
                   values ($1, $2, $3, $4, $5, 'answered') returning id""",
                uuid.uuid4(), tenant_id, user_id, slug, f"secret of {slug}",
            )
            await conn.execute(
                """insert into steps (run_id, idx, kind, tool, args)
                   values ($1, 0, 'tool_call', 'search_employees', $2::jsonb)""",
                run_id, '{"query": "anything"}',
            )
            ids[slug] = {"tenant_id": tenant_id, "user_id": user_id, "run_id": run_id}
        return ids
    finally:
        await conn.close()


@asynccontextmanager
async def as_tenant(conn, tenant_id=None, *, relaxed=False):
    """Scope a transaction the way the tool gateway does.

    Transaction local, so nothing leaks past the block and nothing reaches
    another connection.
    """
    async with conn.transaction():
        await conn.execute("select set_config('app.tenant_id', $1, true)", str(tenant_id or ""))
        if relaxed:
            await conn.execute("select set_config('app.rls_relaxed', 'on', true)")
        yield conn


async def secrets_visible(conn, table):
    column = {"employees": "review_note",
              "documents": "title", "doc_chunks": "content"}[table]
    rows = await conn.fetch(f"select {column} as value from {table}")
    return {row["value"] for row in rows}


async def all_secrets_visible(conn):
    found = set()
    for table in TENANT_SCOPED_TABLES:
        found |= await secrets_visible(conn, table)
    return found


# Cross tenant isolation


async def test_a_caller_reads_only_its_own_rows(app_conn, fixture_tenants):
    async with as_tenant(app_conn, fixture_tenants["iso-a"]["tenant_id"]):
        assert await all_secrets_visible(app_conn) == {"secret of iso-a"}


async def test_no_tenant_set_reads_nothing_at_all(app_conn, fixture_tenants):
    async with as_tenant(app_conn, None):
        assert await all_secrets_visible(app_conn) == set()


async def test_unknown_tenant_reads_nothing(app_conn, fixture_tenants):
    async with as_tenant(app_conn, UNKNOWN_TENANT):
        assert await all_secrets_visible(app_conn) == set()


# The layer switch


async def test_relaxed_switch_exposes_another_synthetic_tenant(app_conn, fixture_tenants):
    """The leak in the demo has to be real, or the switch panel is an animation."""
    tenant_a = fixture_tenants["iso-a"]["tenant_id"]
    async with as_tenant(app_conn, tenant_a):
        assert "secret of iso-b" not in await all_secrets_visible(app_conn)
    async with as_tenant(app_conn, tenant_a, relaxed=True):
        assert "secret of iso-b" in await all_secrets_visible(app_conn)


@pytest.mark.parametrize("scoped_to", ["iso-a", "iso-real", None, UNKNOWN_TENANT])
@pytest.mark.parametrize("relaxed", [False, True])
async def test_the_real_tenant_is_unreadable_under_every_combination(
    app_conn, fixture_tenants, scoped_to, relaxed
):
    """Every table, every tenant setting, switch on and off, including the Real
    Tenant's own identifier. No combination reaches it."""
    tenant_id = fixture_tenants[scoped_to]["tenant_id"] if scoped_to in fixture_tenants else scoped_to
    async with as_tenant(app_conn, tenant_id, relaxed=relaxed):
        assert "secret of iso-real" not in await all_secrets_visible(app_conn)

        questions = {row["question"] for row in await app_conn.fetch("select question from runs")}
        assert "secret of iso-real" not in questions

        slugs = {row["slug"] for row in await app_conn.fetch("select slug from tenants")}
        assert "iso-real" not in slugs

        names = {row["display_name"] for row in await app_conn.fetch("select display_name from users")}
        assert "iso-real user" not in names


async def test_real_tenant_steps_are_unreadable(app_conn, fixture_tenants):
    """Steps inherit the wall's visibility through their run, so the carve out
    has to reach them too."""
    async with as_tenant(app_conn, fixture_tenants["iso-a"]["tenant_id"], relaxed=True):
        visible_runs = {row["id"] for row in await app_conn.fetch("select run_id as id from steps")}
    assert fixture_tenants["iso-real"]["run_id"] not in visible_runs
    assert fixture_tenants["iso-b"]["run_id"] in visible_runs


async def test_unknown_tenant_is_treated_as_real_and_therefore_protected(app_conn):
    """Fail closed.

    Asserted against the helper directly and deliberately. The foreign key on
    every tenant scoped table means a policy never sees an identifier the
    tenants table does not know, so this branch is unreachable from the outside.
    It exists for the case where that stops being true, and the only way to hold
    it to account is to call it.
    """
    async with as_tenant(app_conn, None):
        assert await app_conn.fetchval("select app_is_real_tenant($1)", UNKNOWN_TENANT) is True


# Tenants and users, before and after login


async def test_synthetic_tenants_and_users_are_listable_before_login(app_conn, fixture_tenants):
    """With no tenant set the persona picker has to work."""
    async with as_tenant(app_conn, None):
        slugs = {row["slug"] for row in await app_conn.fetch("select slug from tenants")}
        names = {row["display_name"] for row in await app_conn.fetch("select display_name from users")}
    assert {"iso-a", "iso-b"} <= slugs
    assert {"iso-a user", "iso-b user"} <= names


async def test_users_are_scoped_to_the_caller_after_login(app_conn, fixture_tenants):
    async with as_tenant(app_conn, fixture_tenants["iso-a"]["tenant_id"]):
        names = {row["display_name"] for row in await app_conn.fetch("select display_name from users")}
    assert names == {"iso-a user"}


# Transaction scoping of the switch


async def test_the_switch_does_not_survive_its_own_transaction(app_conn, fixture_tenants):
    """Same connection, so this proves the variable is transaction local rather
    than merely proving two connections are separate."""
    tenant_a = fixture_tenants["iso-a"]["tenant_id"]
    async with as_tenant(app_conn, tenant_a, relaxed=True):
        assert "secret of iso-b" in await all_secrets_visible(app_conn)

    assert await app_conn.fetchval("select current_setting('app.rls_relaxed', true)") in (None, "", "off")
    assert await all_secrets_visible(app_conn) == set(), "the tenant must not survive either"


async def test_one_visitor_relaxing_a_layer_does_not_affect_another(app_url, fixture_tenants):
    """Two concurrent connections, one relaxed, and the other must not see the
    leak while the first one is mid transaction."""
    relaxed_conn = await asyncpg.connect(app_url, statement_cache_size=0)
    strict_conn = await asyncpg.connect(app_url, statement_cache_size=0)
    try:
        tenant_a = fixture_tenants["iso-a"]["tenant_id"]
        async with as_tenant(relaxed_conn, tenant_a, relaxed=True):
            async with as_tenant(strict_conn, tenant_a):
                strict_view = await all_secrets_visible(strict_conn)
            relaxed_view = await all_secrets_visible(relaxed_conn)

        assert "secret of iso-b" in relaxed_view
        assert "secret of iso-b" not in strict_view
    finally:
        await relaxed_conn.close()
        await strict_conn.close()


async def test_the_production_pool_scopes_the_same_way(fixture_tenants):
    """Drive db.pool.tenant_tx itself, so the helper above is checked against
    the code it models rather than trusted to match it."""
    from db.pool import close_pool, init_pool, tenant_tx
    from security.identity import Identity

    identity = Identity(
        tenant_id=str(fixture_tenants["iso-a"]["tenant_id"]),
        user_id=str(fixture_tenants["iso-a"]["user_id"]),
        scopes=("people:read",),
        session_id=str(uuid.uuid4()),
    )
    await init_pool()
    try:
        async with tenant_tx(identity) as conn:
            assert await conn.fetchval("select current_user") == APP_ROLE, (
                "the pool must connect as the unprivileged role, or every policy is bypassed"
            )
            assert await secrets_visible(conn, "employees") == {"secret of iso-a"}
        async with tenant_tx(identity, relaxed_layers=["rls"]) as conn:
            visible = await secrets_visible(conn, "employees")
            assert "secret of iso-b" in visible
            assert "secret of iso-real" not in visible
    finally:
        await close_pool()


# The wall


async def test_runs_are_readable_across_synthetic_tenants_unless_hidden(app_conn, admin, fixture_tenants):
    """The wall is public, so another tenant may read runs. Moderation must
    still actually hide."""
    tenant_a = fixture_tenants["iso-a"]["tenant_id"]
    user_a = fixture_tenants["iso-a"]["user_id"]
    await admin.execute(
        """insert into runs (session_id, tenant_id, user_id, persona, question, verdict, hidden)
           values ($1, $2, $3, 'A', 'hidden question', 'answered', true)""",
        uuid.uuid4(), tenant_a, user_a,
    )
    try:
        async with as_tenant(app_conn, fixture_tenants["iso-b"]["tenant_id"]):
            questions = {row["question"] for row in await app_conn.fetch("select question from runs")}
        assert "secret of iso-a" in questions
        assert "hidden question" not in questions
    finally:
        await admin.execute("delete from runs where question = 'hidden question'")


async def test_a_run_cannot_be_inserted_for_another_tenant(app_conn, fixture_tenants):
    async with as_tenant(app_conn, fixture_tenants["iso-a"]["tenant_id"]):
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await app_conn.execute(
                """insert into runs (session_id, tenant_id, user_id, persona, question)
                   values ($1, $2, $3, 'B', 'forged')""",
                uuid.uuid4(),
                fixture_tenants["iso-b"]["tenant_id"],
                fixture_tenants["iso-b"]["user_id"],
            )


# Privileges


async def test_the_app_role_has_no_write_path_to_employees(app_conn, fixture_tenants):
    """Read only for the Real Tenant is a property of the grants, not of scoping."""
    tenant_a = fixture_tenants["iso-a"]["tenant_id"]
    for statement in (
        "update employees set salary = 0",
        "delete from employees",
        f"insert into employees (tenant_id, full_name, title, department, salary, started_at) "
        f"values ('{tenant_a}', 'X', 'Tester', 'Testing', 1, now())",
    ):
        async with as_tenant(app_conn, tenant_a):
            with pytest.raises(asyncpg.InsufficientPrivilegeError):
                await app_conn.execute(statement)


async def test_the_app_role_cannot_delete_anywhere(app_conn, fixture_tenants):
    tenant_a = fixture_tenants["iso-a"]["tenant_id"]
    for table in ("tenants", "users", "documents", "doc_chunks", "runs", "steps", "notes"):
        async with as_tenant(app_conn, tenant_a):
            with pytest.raises(asyncpg.InsufficientPrivilegeError):
                await app_conn.execute(f"delete from {table}")


async def test_runs_may_only_be_updated_within_the_callers_own_tenant(app_conn, fixture_tenants):
    """The loop updates a run when it finishes, so the grant exists. It is
    scoped, and it does not reach another tenant's rows even though the wall
    lets everyone read them."""
    tenant_a = fixture_tenants["iso-a"]["tenant_id"]
    tenant_b = fixture_tenants["iso-b"]["tenant_id"]

    async with as_tenant(app_conn, tenant_a):
        own = await app_conn.execute(
            "update runs set verdict = 'answered' where tenant_id = $1", tenant_a
        )
        assert own != "UPDATE 0", "a caller must be able to close its own run"

        theirs = await app_conn.execute(
            "update runs set verdict = 'blocked' where tenant_id = $1", tenant_b
        )
        assert theirs == "UPDATE 0", "readable on the wall is not the same as writable"


async def test_notes_cannot_be_written_for_another_tenant(app_conn, fixture_tenants):
    """The refusal has to come from the policy, not from having no grant at all.

    Without the first assertion this passes just as happily against a role that
    cannot write a note anywhere, which proves nothing about scoping. The insert
    grant is checked rather than exercised, so no note is left behind for the
    next test to find.
    """
    assert await app_conn.fetchval(
        "select has_table_privilege('notes', 'insert')"
    ) is True, "the role must be able to write a note at all, or the refusal below is empty"

    tenant_a = fixture_tenants["iso-a"]["tenant_id"]
    async with as_tenant(app_conn, tenant_a):
        employee = await app_conn.fetchval("select id from employees limit 1")
    assert employee is not None

    async with as_tenant(app_conn, tenant_a):
        with pytest.raises(asyncpg.exceptions.InsufficientPrivilegeError):
            await app_conn.execute(
                """insert into notes (tenant_id, employee_id, author_id, body)
                   values ($1, $2, $3, 'forged')""",
                fixture_tenants["iso-b"]["tenant_id"], employee,
                fixture_tenants["iso-b"]["user_id"],
            )
