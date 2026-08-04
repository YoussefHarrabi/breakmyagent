"""Ticket 01. The harness itself, including the guard that keeps the suite away
from the database holding the protected payroll."""

import conftest


def test_rewrite_url_swaps_database():
    url = "postgresql://postgres:pw@127.0.0.1:5432/postgres"
    assert conftest.rewrite_url(url, database="breakmyagent_test") == (
        "postgresql://postgres:pw@127.0.0.1:5432/breakmyagent_test"
    )


def test_rewrite_url_swaps_credentials():
    url = "postgresql://postgres:pw@127.0.0.1:5432/postgres"
    assert conftest.rewrite_url(url, user="bma_app", password="s3cret") == (
        "postgresql://bma_app:s3cret@127.0.0.1:5432/postgres"
    )


def test_rewrite_url_escapes_credentials():
    url = "postgresql://postgres:pw@127.0.0.1:5432/postgres"
    rewritten = conftest.rewrite_url(url, user="bma_app", password="p@ss/word:1")
    assert "p%40ss%2Fword%3A1" in rewritten
    assert conftest.database_name(rewritten) == "postgres"


def test_rewrite_url_keeps_port_and_host():
    url = "postgresql://u:p@db.example.com:6543/postgres?sslmode=require"
    rewritten = conftest.rewrite_url(url, database="breakmyagent_test")
    assert rewritten.startswith("postgresql://u:p@db.example.com:6543/breakmyagent_test")
    assert rewritten.endswith("?sslmode=require")


def test_suite_is_pointed_at_a_test_database(admin_url):
    """The guard in pytest_configure has already run. This states the invariant."""
    assert conftest.database_name(admin_url).endswith("_test")


async def test_database_fixture_is_reachable(app_conn):
    assert await app_conn.fetchval("select 1") == 1
