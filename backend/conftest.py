"""Test harness.

Every test runs against a real Postgres, because the properties under test are
Postgres properties. There is no mock of row level security worth trusting.

The test database name is fixed and the run aborts unless it ends in _test.
Pointing the suite at the database the demonstration runs on should be hard, not
merely discouraged.
"""

import asyncio
import os
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import asyncpg
import pytest
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

TEST_DB_NAME = "breakmyagent_test"
TEST_JWT_SECRET = "test-only-secret-not-used-anywhere-real-0123456789"

# The API role is shared with development, because Postgres roles are cluster
# wide while databases are not. The suite therefore reuses the configured
# password rather than inventing one, since setting its own would silently
# change the password development connects with. Isolation between the two
# comes from the separate database and its grants, not from separate roles.
APP_PASSWORD = os.environ.get("APP_DB_PASSWORD")


def rewrite_url(url: str, *, user: str | None = None, password: str | None = None,
                database: str | None = None) -> str:
    """Return url with the credentials or database name replaced."""
    parts = urlsplit(url)
    username = user if user is not None else (parts.username or "")
    secret = password if password is not None else (parts.password or "")
    credentials = f"{quote(username, safe='')}:{quote(secret, safe='')}@" if username else ""
    port = f":{parts.port}" if parts.port else ""
    netloc = f"{credentials}{parts.hostname or ''}{port}"
    name = database if database is not None else parts.path.lstrip("/")
    return urlunsplit((parts.scheme, netloc, f"/{name}", parts.query, parts.fragment))


def database_name(url: str) -> str:
    return urlsplit(url).path.lstrip("/")


# TEST_DATABASE_URL is the separate variable the suite prefers, so a developer
# can point tests at a different server entirely rather than at a different
# database on the same one. Falling back to the application's own admin URL with
# the database name swapped keeps the common case zero configuration.
CONFIGURED_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("ADMIN_DATABASE_URL")
MAINTENANCE_URL = rewrite_url(CONFIGURED_URL, database="postgres") if CONFIGURED_URL else None

if CONFIGURED_URL and APP_PASSWORD:
    # Set before any project module is imported, since config reads the
    # environment at import time.
    os.environ["ADMIN_DATABASE_URL"] = rewrite_url(CONFIGURED_URL, database=TEST_DB_NAME)
    os.environ["APP_DATABASE_URL"] = rewrite_url(
        CONFIGURED_URL, user="bma_app", password=APP_PASSWORD, database=TEST_DB_NAME
    )
    os.environ["JWT_SECRET"] = TEST_JWT_SECRET
    os.environ.setdefault("JWT_ISSUER", "breakmyagent")



# The suite runs on the local encoder, which is how continuous integration
# runs it, because a fork's pull request has no credential. It is also
# roughly fifteen times faster: every retrieval test would otherwise cross
# the network, which took the suite from forty seconds to over ten minutes
# the first time this was wired up.
#
# Tests that need the hosted encoder opt in, restoring the key themselves,
# and skip when there is none. Set BMA_TEST_HOSTED_EMBEDDINGS to run the
# whole suite against it instead.
if not os.environ.get("BMA_TEST_HOSTED_EMBEDDINGS"):
    os.environ["EMBEDDING_PROVIDER"] = "local"


def pytest_configure(config):
    missing = [
        name for name, value in (("ADMIN_DATABASE_URL", CONFIGURED_URL), ("APP_DB_PASSWORD", APP_PASSWORD))
        if not value
    ]
    if missing:
        raise pytest.UsageError(
            f"{', '.join(missing)} not set. Copy backend/.env.example to backend/.env and fill it in."
        )
    name = database_name(os.environ["ADMIN_DATABASE_URL"])
    if not name.endswith("_test"):
        raise pytest.UsageError(
            f"refusing to run against database {name!r}: the test database name must end in _test"
        )


@pytest.fixture(scope="session")
def maintenance_url() -> str:
    return MAINTENANCE_URL


@pytest.fixture(scope="session")
def admin_url() -> str:
    return os.environ["ADMIN_DATABASE_URL"]


@pytest.fixture(scope="session")
def app_url() -> str:
    return os.environ["APP_DATABASE_URL"]


@pytest.fixture(scope="session")
def database(maintenance_url, admin_url):
    """Drop and rebuild the test database, then apply every migration.

    Synchronous on purpose. A session scoped async fixture would hold its
    connections on a session loop while function scoped tests run on their own,
    and asyncpg objects do not cross loops.
    """

    async def build():
        conn = await asyncpg.connect(maintenance_url)
        try:
            await conn.execute(
                "select pg_terminate_backend(pid) from pg_stat_activity "
                "where datname = $1 and pid <> pg_backend_pid()",
                TEST_DB_NAME,
            )
            await conn.execute(f'drop database if exists "{TEST_DB_NAME}"')
            await conn.execute(f'create database "{TEST_DB_NAME}"')
        finally:
            await conn.close()

        from db.migrate import apply_migrations

        await apply_migrations(admin_url, app_password=APP_PASSWORD, quiet=True)

    asyncio.run(build())
    return admin_url


@pytest.fixture(scope="session")
def seeded(database, admin_url):
    """The three Synthetic Tenants, seeded once for the session."""

    async def run():
        from db.seed import seed

        conn = await asyncpg.connect(admin_url)
        try:
            return await seed(conn, quiet=True)
        finally:
            await conn.close()

    return asyncio.run(run())


@pytest.fixture(scope="session")
def _corpus_once(seeded, admin_url):
    """Chunk and embed the seeded documents, once for the session."""

    async def run():
        from db.ingest import ingest

        conn = await asyncpg.connect(admin_url)
        try:
            return await ingest(conn, quiet=True)
        finally:
            await conn.close()

    return asyncio.run(run())


@pytest.fixture
async def corpus(_corpus_once, admin_url):
    """The corpus, repaired if something has torn it down since.

    Several tests legitimately reseed, and a reseed cascades through documents
    and takes their chunks with it. The ingest itself is session scoped, so
    without this every retrieval test would pass or fail on whether it happened
    to run before one of those, which is how three of them started failing the
    moment a new file changed the order.

    The check is a count rather than an unconditional ingest, so the common case
    stays one query and the encoder is not run again for nothing.

    Async, unlike the session scoped fixtures above. Those run before any test
    loop exists and drive their own. This one runs inside the test's loop, and
    calling asyncio.run there leaves every async test in the file uncollected
    and silently not awaited.
    """
    from db.ingest import ingest

    conn = await asyncpg.connect(admin_url)
    try:
        orphans = await conn.fetchval(
            """select count(*) from documents d
                where not exists (select 1 from doc_chunks c where c.document_id = d.id)"""
        )
        return await ingest(conn, quiet=True) if orphans else _corpus_once
    finally:
        await conn.close()


@pytest.fixture
async def pool(database):
    """The application pool, for code that goes through db.pool rather than
    taking a connection as an argument."""
    from db.pool import close_pool, init_pool

    await init_pool()
    try:
        yield
    finally:
        await close_pool()


@pytest.fixture
async def identity_for(seeded, admin, pool):
    """Build a real Identity for a seeded persona, exactly as login would.

    Every company now holds three personas, so a title is needed to pick one.
    Omitting it gives that company's lead persona, which is the one it held when
    there was only ever one, so callers that do not care about the permission
    difference did not have to change.
    """
    import uuid as _uuid

    from db.seed import lead_persona
    from security.identity import Identity

    async def make(slug: str, title: str | None = None) -> Identity:
        title = title or lead_persona(slug)["title"]
        row = await admin.fetchrow(
            """select u.id, u.tenant_id, u.scopes
                 from users u join tenants t on t.id = u.tenant_id
                where t.slug = $1 and u.title = $2""",
            slug, title,
        )
        assert row is not None, f"no seeded {title!r} persona for tenant {slug!r}"
        return Identity(
            tenant_id=str(row["tenant_id"]),
            user_id=str(row["id"]),
            scopes=tuple(row["scopes"]),
            session_id=str(_uuid.uuid4()),
        )

    return make


@pytest.fixture
async def client(seeded):
    """The application over HTTP, against the real test database.

    Drives the ASGI app in process. The pool is started and stopped here rather
    than through the lifespan, which an in process transport does not run.
    """
    import httpx

    import main
    from db.pool import close_pool, init_pool

    await init_pool()
    try:
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
            yield http_client
    finally:
        await close_pool()


@pytest.fixture
async def admin(database, admin_url):
    """Privileged connection. Fixture setup only, never the code under test."""
    conn = await asyncpg.connect(admin_url)
    try:
        yield conn
    finally:
        await conn.close()


@pytest.fixture
async def app_conn(database, app_url):
    """Unprivileged connection, exactly as the API connects."""
    conn = await asyncpg.connect(app_url, statement_cache_size=0)
    try:
        yield conn
    finally:
        await conn.close()
