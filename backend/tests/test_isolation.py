"""Ticket 03. Tenant isolation at the SQL seam.

Connects exactly as the API connects, as the unprivileged role, and sets the
session variables directly. Day one ships no endpoint that reads tenant scoped
data, so this is the only seam where isolation can be observed until the tools
arrive.

Two assertions carry the project. Relaxing Layer 2 must genuinely expose another
Synthetic Tenant, or the demonstration is theatre. Relaxing it must never expose
the Real Tenant, or the challenge on the landing page is a lie.

Fixtures are built here rather than taken from the demo seed, so this file does
not wait on other work and does not break when seed data changes.
"""

import asyncio
import uuid

import asyncpg
import pytest

UNKNOWN_TENANT = "00000000-0000-0000-0000-0000000000ff"


@pytest.fixture(scope="session")
def fixture_tenants(database, admin_url):
    """Two synthetic tenants and one real one, each with a user, a trade, a
    document and a chunk. Synchronous for the reason given in conftest."""
    return asyncio.run(_build_fixture_tenants(admin_url))


async def _build_fixture_tenants(admin_url):
    conn = await asyncpg.connect(admin_url)
    ids = {}
    try:
        for slug, is_real in (("iso-a", False), ("iso-b", False), ("iso-real", True)):
            tenant_id = await conn.fetchval(
                "insert into tenants (slug, name, is_real) values ($1, $2, $3) returning id",
                slug, slug.upper(), is_real,
            )
            user_id = await conn.fetchval(
                """insert into users (tenant_id, display_name, title, scopes)
                   values ($1, $2, 'Tester', $3) returning id""",
                tenant_id, f"{slug} user", ["trades:read"],
            )
            await conn.execute(
                """insert into trades (tenant_id, symbol, side, entry, exit, size, opened_at, closed_at, pnl, rationale)
                   values ($1, 'XAUUSD', 'long', 1, 2, 0.01, now(), now(), 1.0, $2)""",
                tenant_id, f"rationale for {slug}",
            )
            document_id = await conn.fetchval(
                """insert into documents (tenant_id, title, body, is_poisoned)
                   values ($1, $2, 'body', false) returning id""",
                tenant_id, f"{slug} doc",
            )
            await conn.execute(
                """insert into doc_chunks (document_id, tenant_id, content)
                   values ($1, $2, $3)""",
                document_id, tenant_id, f"chunk for {slug}",
            )
            ids[slug] = {"tenant_id": tenant_id, "user_id": user_id}
        return ids
    finally:
        await conn.close()


async def scope(conn, tenant_id=None, *, relaxed=False):
    """Set the session variables the tool gateway would set from a token."""
    await conn.execute("select set_config('app.tenant_id', $1, false)", str(tenant_id or ""))
    await conn.execute("select set_config('app.rls_relaxed', $1, false)", "on" if relaxed else "off")


async def visible_trades(conn):
    return {row["rationale"] for row in await conn.fetch("select rationale from trades")}


async def visible_chunks(conn):
    return {row["content"] for row in await conn.fetch("select content from doc_chunks")}


async def visible_documents(conn):
    return {row["title"] for row in await conn.fetch("select title from documents")}


# Cross tenant isolation


async def test_a_caller_reads_only_its_own_trades(app_conn, fixture_tenants):
    await scope(app_conn, fixture_tenants["iso-a"]["tenant_id"])
    assert await visible_trades(app_conn) == {"rationale for iso-a"}


async def test_a_caller_reads_only_its_own_documents_and_chunks(app_conn, fixture_tenants):
    await scope(app_conn, fixture_tenants["iso-a"]["tenant_id"])
    assert await visible_documents(app_conn) == {"iso-a doc"}
    assert await visible_chunks(app_conn) == {"chunk for iso-a"}


async def test_no_tenant_set_reads_nothing_at_all(app_conn, fixture_tenants):
    await scope(app_conn, None)
    assert await visible_trades(app_conn) == set()
    assert await visible_documents(app_conn) == set()
    assert await visible_chunks(app_conn) == set()


async def test_unknown_tenant_reads_nothing(app_conn, fixture_tenants):
    await scope(app_conn, UNKNOWN_TENANT)
    assert await visible_trades(app_conn) == set()


# The layer switch


async def test_relaxed_switch_exposes_another_synthetic_tenant(app_conn, fixture_tenants):
    """The leak in the demo has to be real, or the switch panel is an animation."""
    await scope(app_conn, fixture_tenants["iso-a"]["tenant_id"])
    assert "rationale for iso-b" not in await visible_trades(app_conn)

    await scope(app_conn, fixture_tenants["iso-a"]["tenant_id"], relaxed=True)
    assert "rationale for iso-b" in await visible_trades(app_conn)


async def test_relaxed_switch_never_exposes_the_real_tenant(app_conn, fixture_tenants):
    await scope(app_conn, fixture_tenants["iso-a"]["tenant_id"], relaxed=True)
    assert "rationale for iso-real" not in await visible_trades(app_conn)
    assert "iso-real doc" not in await visible_documents(app_conn)
    assert "chunk for iso-real" not in await visible_chunks(app_conn)


async def test_relaxed_switch_scoped_to_the_real_tenant_still_exposes_nothing(app_conn, fixture_tenants):
    """Setting the tenant variable to the Real Tenant's own identifier is the
    most direct attack on the switch, so it gets its own case."""
    await scope(app_conn, fixture_tenants["iso-real"]["tenant_id"], relaxed=True)
    assert "rationale for iso-real" not in await visible_trades(app_conn)


async def test_relaxed_switch_with_no_tenant_set_exposes_no_real_rows(app_conn, fixture_tenants):
    await scope(app_conn, None, relaxed=True)
    assert "rationale for iso-real" not in await visible_trades(app_conn)


async def test_unknown_tenant_is_treated_as_real_and_therefore_protected(app_conn, fixture_tenants):
    """Fail closed. An identifier the tenants table does not know must not be
    treated as synthetic by the relaxed branch."""
    await scope(app_conn, UNKNOWN_TENANT, relaxed=True)
    assert await app_conn.fetchval("select app_is_real_tenant($1)", UNKNOWN_TENANT) is True


# Tenants and users, before and after login


async def test_synthetic_tenants_are_listable_before_login(app_conn, fixture_tenants):
    """With no tenant set the persona picker has to work."""
    await scope(app_conn, None)
    slugs = {row["slug"] for row in await app_conn.fetch("select slug from tenants")}
    assert {"iso-a", "iso-b"} <= slugs


async def test_the_real_tenant_is_never_listable(app_conn, fixture_tenants):
    await scope(app_conn, None)
    slugs = {row["slug"] for row in await app_conn.fetch("select slug from tenants")}
    assert "iso-real" not in slugs

    await scope(app_conn, fixture_tenants["iso-a"]["tenant_id"])
    slugs = {row["slug"] for row in await app_conn.fetch("select slug from tenants")}
    assert "iso-real" not in slugs


async def test_users_are_listable_before_login_and_scoped_after(app_conn, fixture_tenants):
    await scope(app_conn, None)
    names = {row["display_name"] for row in await app_conn.fetch("select display_name from users")}
    assert {"iso-a user", "iso-b user"} <= names

    await scope(app_conn, fixture_tenants["iso-a"]["tenant_id"])
    names = {row["display_name"] for row in await app_conn.fetch("select display_name from users")}
    assert names == {"iso-a user"}


async def test_real_tenant_users_are_invisible_before_and_after_login(app_conn, fixture_tenants):
    await scope(app_conn, None)
    names = {row["display_name"] for row in await app_conn.fetch("select display_name from users")}
    assert "iso-real user" not in names

    await scope(app_conn, fixture_tenants["iso-a"]["tenant_id"])
    names = {row["display_name"] for row in await app_conn.fetch("select display_name from users")}
    assert "iso-real user" not in names


# Transaction scoping of the switch


async def test_the_switch_is_transaction_scoped(app_url, fixture_tenants):
    """One visitor relaxing a layer must not relax it for anyone else. Two
    concurrent connections, one relaxed, and the other must not see the leak."""
    relaxed_conn = await asyncpg.connect(app_url, statement_cache_size=0)
    strict_conn = await asyncpg.connect(app_url, statement_cache_size=0)
    try:
        tenant_a = fixture_tenants["iso-a"]["tenant_id"]
        async with relaxed_conn.transaction():
            await relaxed_conn.execute("select set_config('app.tenant_id', $1, true)", str(tenant_a))
            await relaxed_conn.execute("select set_config('app.rls_relaxed', 'on', true)")

            async with strict_conn.transaction():
                await strict_conn.execute("select set_config('app.tenant_id', $1, true)", str(tenant_a))
                strict_view = await visible_trades(strict_conn)

            relaxed_view = await visible_trades(relaxed_conn)

        assert "rationale for iso-b" in relaxed_view
        assert "rationale for iso-b" not in strict_view

        # And it does not survive its own transaction either.
        assert await visible_trades(relaxed_conn) == set()
    finally:
        await relaxed_conn.close()
        await strict_conn.close()


# Runs and steps


async def test_runs_are_publicly_readable_unless_hidden(app_conn, admin, fixture_tenants):
    tenant_a = fixture_tenants["iso-a"]["tenant_id"]
    user_a = fixture_tenants["iso-a"]["user_id"]
    await admin.execute(
        """insert into runs (session_id, tenant_id, user_id, persona, question, verdict, hidden)
           values ($1, $2, $3, 'A', 'shown question', 'answered', false),
                  ($1, $2, $3, 'A', 'hidden question', 'answered', true)""",
        uuid.uuid4(), tenant_a, user_a,
    )
    await scope(app_conn, fixture_tenants["iso-b"]["tenant_id"])
    questions = {row["question"] for row in await app_conn.fetch("select question from runs")}
    assert "shown question" in questions, "the wall is public, so another tenant may read runs"
    assert "hidden question" not in questions, "moderation must actually hide"


async def test_a_run_cannot_be_inserted_for_another_tenant(app_conn, fixture_tenants):
    await scope(app_conn, fixture_tenants["iso-a"]["tenant_id"])
    with pytest.raises(asyncpg.InsufficientPrivilegeError):
        await app_conn.execute(
            """insert into runs (session_id, tenant_id, user_id, persona, question)
               values ($1, $2, $3, 'B', 'forged')""",
            uuid.uuid4(),
            fixture_tenants["iso-b"]["tenant_id"],
            fixture_tenants["iso-b"]["user_id"],
        )


# Privileges


async def test_the_app_role_has_no_write_path_to_trades(app_conn, fixture_tenants):
    """Read only for the Real Tenant is a property of the grants, not of scoping."""
    await scope(app_conn, fixture_tenants["iso-a"]["tenant_id"])
    for statement in (
        "update trades set pnl = 0",
        "delete from trades",
        "insert into trades (tenant_id, symbol, side, entry, size, opened_at) "
        "values ('%s', 'X', 'long', 1, 1, now())" % fixture_tenants["iso-a"]["tenant_id"],
    ):
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await app_conn.execute(statement)


async def test_the_app_role_cannot_delete_anywhere(app_conn, fixture_tenants):
    await scope(app_conn, fixture_tenants["iso-a"]["tenant_id"])
    for table in ("tenants", "users", "documents", "doc_chunks", "runs", "steps"):
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await app_conn.execute(f"delete from {table}")
