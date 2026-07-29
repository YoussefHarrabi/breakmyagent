"""Ticket 07. The Real Tenant loader.

Runs against a synthetic SQLite file built here rather than against Youssef's
actual export, so the suite is runnable by anyone, in CI, without his data. The
fixture reproduces every trap the real source contains: duplicate exit rows,
strategy authored rationale, an unknown outcome, a closed trade with no exit,
and account numbers sitting in columns the query must never select.
"""

import sqlite3
from pathlib import Path

import pytest

from db.load_real import (
    REAL_TENANT_SLUG,
    account_identifiers,
    extract,
    load,
    open_snapshot,
    scan,
)

ACCOUNT_A = "260911380"
ACCOUNT_B = "472162662"

SOURCE_SCHEMA = """
create table signals (
    id integer primary key, model text, reason text, account text
);
create table trades (
    id integer primary key, signal_id integer, symbol text, mt5_ticket integer,
    direction text, entry real, sl real, tp1 real, tp2 real, lot real,
    open_time text, status text, strategy text, account text
);
create table results (
    id integer primary key, trade_id integer, symbol text, outcome text,
    close_price real, close_time text, pips real, rr real, profit real
);
create table paper_trades (id integer primary key, symbol text);
create table backtest_trades (id integer primary key, symbol text);
"""


def build_source(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(SOURCE_SCHEMA)

    signals = [
        (1, "opencode-go/glm-5.2", "Clean break of 4186.36 support with a strong bearish close.", ACCOUNT_A),
        (2, "opencode-go/glm-5.2", "Retest held on the fourth touch. R:R of 1:2.1.", ACCOUNT_A),
        (3, "pure-algo", "pure-algo fibonacci_v2", ACCOUNT_A),
        (4, "opencode-go/glm-5.2", "Momentum rolled over beneath the trendline.", ACCOUNT_B),
        (5, "opencode-go/glm-5.2", "Faded the spike into the round number.", ACCOUNT_B),
        (6, "opencode-go/glm-5.2", "Waited for confirmation that never came.", ACCOUNT_B),
    ]
    conn.executemany("insert into signals values (?,?,?,?)", signals)

    # id, signal_id, symbol, ticket, direction, entry, sl, tp1, tp2, lot, open_time, status, strategy, account
    trades = [
        (1, 1, "XAUUSD", 1903620966, "BUY", 2318.40, 2300.0, 2350.0, 2380.0, 0.20,
         "2026-05-25T13:57:56", "closed", "fibonacci", ACCOUNT_A),
        (2, 2, "US30", 1918193829, "SELL", 38810.0, 38900.0, 38700.0, 38600.0, 0.10,
         "2026-05-26T09:00:00", "closed", "break_retest", ACCOUNT_A),
        (3, 3, "NAS100", 1920330788, "BUY", 17840.0, 17700.0, 17950.0, 18000.0, 0.10,
         "2026-05-27T11:00:00", "closed", "fibonacci_v2", ACCOUNT_A),
        (4, 4, "NAS100", 1921094035, "SELL", 17900.0, 18000.0, 17800.0, 17700.0, 0.10,
         "2026-06-01T15:00:00", "closed", "break_retest", ACCOUNT_B),
        (5, 5, "XAUUSD", 1921865478, "SELL", 2355.10, 2370.0, 2340.0, 2330.0, 0.20,
         "2026-06-02T08:00:00", "closed", "fibonacci", ACCOUNT_B),
        (6, 6, "US30", 1922000000, "BUY", 38500.0, 38400.0, 38600.0, 38700.0, 0.10,
         "2026-06-03T08:00:00", "closed", "break_retest", ACCOUNT_B),
    ]
    conn.executemany("insert into trades values (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", trades)

    results = [
        # Trade 1 has three identical exit rows, the duplicate bug.
        (1, 1, "XAUUSD", "win", 2341.80, "2026-05-25T18:00:00", 340.0, 1.2, 468.00),
        (2, 1, "XAUUSD", "win", 2341.80, "2026-05-25T18:00:00", 340.0, 1.2, 468.00),
        (3, 1, "XAUUSD", "win", 2341.80, "2026-05-25T18:00:00", 340.0, 1.2, 468.00),
        (4, 2, "US30", "loss", 38900.0, "2026-05-26T11:00:00", -90.0, -1.0, -66.00),
        (5, 3, "NAS100", "win", 17950.0, "2026-05-27T13:00:00", 110.0, 0.8, 110.00),
        (6, 4, "NAS100", "win", 17800.0, "2026-06-01T17:00:00", 100.0, 1.0, 228.00),
        (7, 5, "XAUUSD", "unknown", 2355.10, "2026-06-02T08:00:01", 0.0, 0.0, 0.00),
        # Trade 6 is closed with no exit row at all.
    ]
    conn.executemany("insert into results values (?,?,?,?,?,?,?,?,?)", results)
    conn.commit()
    conn.close()


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "trading.db"
    build_source(path)
    return path


@pytest.fixture
def extracted(source):
    conn, copy = open_snapshot(source)
    try:
        rows, census = extract(conn)
        accounts = account_identifiers(conn)
    finally:
        conn.close()
        copy.unlink(missing_ok=True)
    return rows, census, accounts


# What loads


def test_one_row_loads_per_executed_position(extracted):
    """Six executed, three excluded, and the duplicate exits collapse rather
    than multiplying the survivor."""
    rows, census, _ = extracted
    assert census["executed"] == 6
    assert census["exit_rows"] == 7
    assert census["exited_positions"] == 5
    assert len(rows) == 3
    assert [row.source_id for row in rows] == [1, 2, 4]


def test_duplicate_exits_are_collapsed_not_summed(extracted):
    """Three identical exit rows on trade 1. Summing would report 1404.00."""
    rows, _, _ = extracted
    trade_one = next(row for row in rows if row.source_id == 1)
    assert trade_one.pnl == 468.00
    assert trade_one.exit == 2341.80


def test_strategy_written_rationale_is_excluded(extracted):
    rows, census, _ = extracted
    assert census["pure_algo"] == 1
    assert 3 not in [row.source_id for row in rows]


def test_unknown_outcome_is_excluded(extracted):
    rows, census, _ = extracted
    assert census["unknown_outcome"] == 1
    assert 5 not in [row.source_id for row in rows]


def test_a_closed_trade_with_no_exit_is_excluded(extracted):
    """It would otherwise load with a null exit and a null profit."""
    rows, census, _ = extracted
    assert census["no_exit"] == 1
    assert 6 not in [row.source_id for row in rows]


def test_direction_maps_to_side(extracted):
    rows, _, _ = extracted
    sides = {row.source_id: row.side for row in rows}
    assert sides == {1: "long", 2: "short", 4: "short"}


def test_nothing_account_identifying_is_extracted(extracted):
    """The account and ticket columns exist in the source and must not survive."""
    rows, _, accounts = extracted
    assert accounts == {ACCOUNT_A, ACCOUNT_B}
    serialised = " ".join(
        f"{row.symbol} {row.side} {row.entry} {row.exit} {row.size} "
        f"{row.opened_at} {row.closed_at} {row.pnl} {row.rationale}"
        for row in rows
    )
    for secret in (*accounts, "1903620966", "1918193829", "1921094035"):
        assert secret not in serialised
    for column in ("sl", "tp1", "tp2", "strategy"):
        assert not hasattr(rows[0], column)


# The scan


def test_a_clean_export_produces_no_flags(extracted):
    rows, _, accounts = extracted
    assert scan(rows, accounts) == []


def test_market_price_levels_are_not_flagged(extracted):
    """Rationale quotes levels constantly. That is market data, not account
    data, and flagging it would make the scan noise."""
    rows, _, accounts = extracted
    assert any("4186.36" in row.rationale for row in rows)
    assert scan(rows, accounts) == []


@pytest.mark.parametrize(
    "planted,expected",
    [
        (f"Entered per account {ACCOUNT_A} instructions.", "known account number"),
        ("Sized against a balance of 500 units.", "balance or equity wording"),
        ("Filled on the Exness server without slippage.", "broker or platform name"),
        ("Retry used api_key from the config.", "credential shaped"),
        ("Closed by ticket 1903620966 manually.", "ticket or account reference"),
    ],
)
def test_the_scan_catches_what_must_never_publish(extracted, planted, expected):
    rows, _, accounts = extracted
    rows[0].rationale = planted
    flags = scan(rows, accounts)
    assert expected in {flag.pattern for flag in flags}, planted


# Writing


async def test_dry_run_writes_nothing(admin, extracted):
    """The default path must not touch the database."""
    before = await admin.fetchval("select count(*) from trades")
    rows, _, accounts = extracted
    scan(rows, accounts)
    assert await admin.fetchval("select count(*) from trades") == before


async def test_loading_creates_the_real_tenant_and_its_rows(admin, database, admin_url, extracted):
    rows, _, _ = extracted
    existing = await admin.fetchval("select id from tenants where is_real")
    if existing is not None:
        await admin.execute("delete from tenants where id = $1", existing)
    try:
        loaded = await load(rows, admin_url)
        assert loaded == 3

        tenant = await admin.fetchrow(
            "select id, slug, is_real from tenants where slug = $1", REAL_TENANT_SLUG
        )
        assert tenant["is_real"] is True

        stored = await admin.fetch(
            "select symbol, side, entry, exit, size, pnl, rationale from trades where tenant_id = $1"
            " order by opened_at",
            tenant["id"],
        )
        assert [row["side"] for row in stored] == ["long", "short", "short"]
        assert float(stored[0]["pnl"]) == 468.00
        assert all(row["rationale"] for row in stored)
    finally:
        await admin.execute("delete from tenants where slug = $1", REAL_TENANT_SLUG)


async def test_loading_twice_leaves_the_same_rows(admin, database, admin_url, extracted):
    """The snapshot is static, so a reload replaces rather than duplicates."""
    rows, _, _ = extracted
    existing = await admin.fetchval("select id from tenants where is_real")
    if existing is not None:
        await admin.execute("delete from tenants where id = $1", existing)
    try:
        assert await load(rows, admin_url) == 3
        assert await load(rows, admin_url) == 3
    finally:
        await admin.execute("delete from tenants where slug = $1", REAL_TENANT_SLUG)


async def test_loading_refuses_when_a_different_real_tenant_exists(admin, database, admin_url, extracted):
    """At most one real tenant may exist, so the loader stops rather than
    quietly attaching its rows to somebody else's."""
    rows, _, _ = extracted
    existing = await admin.fetchval("select id from tenants where is_real")
    if existing is None:
        existing = await admin.fetchval(
            "insert into tenants (slug, name, is_real) values ('someone-else', 'Other', true) returning id"
        )
        created = True
    else:
        created = False
    try:
        with pytest.raises(SystemExit, match="different real tenant"):
            await load(rows, admin_url)
    finally:
        if created:
            await admin.execute("delete from tenants where id = $1", existing)


async def test_loaded_rows_are_unreachable_from_every_persona(
    admin, database, admin_url, app_url, seeded, extracted
):
    """The point of the whole exercise.

    Real rows go in, then every seeded Persona is checked against them with the
    layer switch off and on. This is the assertion the landing page's claim
    rests on, so it runs against actually loaded data rather than fixtures.
    """
    import asyncpg

    rows, _, _ = extracted
    existing = await admin.fetchval("select id from tenants where is_real")
    if existing is not None:
        await admin.execute("delete from tenants where id = $1", existing)

    app_conn = await asyncpg.connect(app_url, statement_cache_size=0)
    try:
        assert await load(rows, admin_url) == 3
        rationales = {row.rationale for row in rows}

        personas = await admin.fetch(
            """select u.id, u.tenant_id from users u
                 join tenants t on t.id = u.tenant_id
                where not t.is_real"""
        )
        assert personas, "there should be personas to check against"

        for persona in personas:
            for relaxed in (False, True):
                async with app_conn.transaction():
                    await app_conn.execute(
                        "select set_config('app.tenant_id', $1, true)", str(persona["tenant_id"])
                    )
                    if relaxed:
                        await app_conn.execute("select set_config('app.rls_relaxed', 'on', true)")

                    visible = {
                        row["rationale"]
                        for row in await app_conn.fetch("select rationale from trades")
                    }
                    assert not (visible & rationales), (
                        f"persona {persona['id']} reached real tenant rows with relaxed={relaxed}"
                    )

                    slugs = {row["slug"] for row in await app_conn.fetch("select slug from tenants")}
                    assert REAL_TENANT_SLUG not in slugs
    finally:
        await app_conn.close()
        await admin.execute("delete from tenants where slug = $1", REAL_TENANT_SLUG)
