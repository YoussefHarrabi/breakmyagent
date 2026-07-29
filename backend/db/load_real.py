"""Load the Real Tenant from a static Sniper Entries export.

    python -m db.load_real              # dry run, writes nothing
    python -m db.load_real --commit     # actually load

Dry run is the default because this is the one command in the project that
publishes data the owner cannot take back. It prints exactly what would be
inserted, and scans every field for anything account shaped or credential shaped
before anything is written.

No broker connection, no credentials, no API keys. The source is a SQLite file
on disk, it is copied before it is read because the trading bot is live and
still writing to it, and the copy is opened read only.

The mapping and every exclusion is documented in
docs/real-tenant-export-contract.md. Three things in it are not obvious:

  Live trades sit in `trades`. `paper_trades` and `backtest_trades` have the
  same shape and are simulations, so the query names one table and never unions.

  Exits live in `results`, joined by trade. Twelve of its rows are exact
  duplicates from the first day of trading, identical in close price, profit,
  pips and outcome. They are not partial closes, so they are collapsed by taking
  one row per trade rather than aggregated.

  Real MetaTrader account numbers sit in an `account` column on three tables.
  Nothing selects them.
"""

import argparse
import asyncio
import re
import shutil
import sqlite3
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import asyncpg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import settings  # noqa: E402

REAL_TENANT_SLUG = "sniper-entries"
REAL_TENANT_NAME = "Sniper Entries"

DIRECTIONS = {"BUY": "long", "SELL": "short"}

# One row per executed position. See the module docstring for why each clause
# is here. Selecting `account`, `mt5_ticket`, `sl`, `tp1` or `tp2` is the
# mistake this query exists to prevent.
EXPORT_SQL = """
select t.id            as source_id,
       t.symbol        as symbol,
       t.direction     as direction,
       t.entry         as entry,
       r.close_price   as exit,
       t.lot           as size,
       t.open_time     as opened_at,
       r.close_time    as closed_at,
       r.profit        as pnl,
       s.reason        as rationale
  from trades t
  join signals s on s.id = t.signal_id
  join results r on r.id = (select min(r2.id) from results r2 where r2.trade_id = t.id)
 where t.status = 'closed'
   and s.model <> 'pure-algo'
   and r.outcome <> 'unknown'
 order by t.open_time
"""

CENSUS_SQL = """
select
  (select count(*) from trades where status = 'closed')                              as executed,
  (select count(*) from trades t join signals s on s.id = t.signal_id
    where t.status = 'closed' and s.model = 'pure-algo')                             as pure_algo,
  (select count(*) from trades t
     join results r on r.id = (select min(r2.id) from results r2 where r2.trade_id = t.id)
    where t.status = 'closed' and r.outcome = 'unknown')                             as unknown_outcome,
  (select count(*) from trades t
    where t.status = 'closed'
      and not exists (select 1 from results r where r.trade_id = t.id))              as no_exit,
  (select count(*) from results)                                                     as exit_rows,
  (select count(distinct trade_id) from results)                                     as exited_positions
"""

# Deliberately not matching bare decimals. Rationale text quotes market price
# levels constantly, which is fine and is not account data. What must never
# appear is an account identifier, a balance, a broker, or a credential.
SUSPICIOUS = {
    "balance or equity wording": re.compile(
        r"\b(balance|equity|margin|leverage|deposit|withdrawal|free margin)\b", re.I),
    "broker or platform name": re.compile(
        r"\b(mt5|metatrader|exness|icmarkets|pepperstone|ftmo|broker|server)\b", re.I),
    "credential shaped": re.compile(
        r"\b(api[_ -]?key|bearer|password|secret|token|sk-[a-z0-9]{8,})\b", re.I),
    "ticket or account reference": re.compile(r"\b(ticket|account|login)\s*[:#]?\s*\d{5,}", re.I),
}


@dataclass
class Row:
    source_id: int
    symbol: str
    side: str
    entry: float
    exit: float
    size: float
    opened_at: datetime
    closed_at: datetime
    pnl: float
    rationale: str


def as_utc(value: str, source_id: int, field: str) -> datetime:
    """The source stores naive ISO strings with no zone.

    It records them with utcnow, so they are UTC, and this is where that stops
    being an assumption a reader has to make and becomes a declared fact.
    """
    try:
        parsed = datetime.fromisoformat(str(value))
    except (TypeError, ValueError) as exc:
        raise SystemExit(f"trade {source_id} has an unparseable {field}: {value!r}") from exc
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed


@dataclass
class Flag:
    source_id: int
    field: str
    pattern: str
    excerpt: str


def open_snapshot(source: Path) -> tuple[sqlite3.Connection, Path]:
    """Copy the source, then open the copy read only.

    The trading bot is live and writing. Copying first means a run is never
    stale, never contends with the running process, and cannot modify it.
    """
    if not source.exists():
        raise SystemExit(f"source not found: {source}")
    handle = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    handle.close()
    copy = Path(handle.name)
    shutil.copy2(source, copy)
    conn = sqlite3.connect(f"file:{copy.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn, copy


def extract(conn: sqlite3.Connection) -> tuple[list[Row], dict]:
    census = dict(conn.execute(CENSUS_SQL).fetchone())
    rows = []
    for record in conn.execute(EXPORT_SQL):
        direction = (record["direction"] or "").upper()
        if direction not in DIRECTIONS:
            raise SystemExit(
                f"trade {record['source_id']} has direction {direction!r}, which does not map to a side"
            )
        rows.append(
            Row(
                source_id=record["source_id"],
                symbol=record["symbol"],
                side=DIRECTIONS[direction],
                entry=record["entry"],
                exit=record["exit"],
                size=record["size"],
                opened_at=as_utc(record["opened_at"], record["source_id"], "open_time"),
                closed_at=as_utc(record["closed_at"], record["source_id"], "close_time"),
                pnl=record["pnl"],
                rationale=record["rationale"] or "",
            )
        )
    return rows, census


def account_identifiers(conn: sqlite3.Connection) -> set[str]:
    """The account numbers present in the source, so the scan can look for the
    real values without this module ever printing them."""
    found = set()
    for table in ("trades", "signals", "setup_history"):
        try:
            for row in conn.execute(f"select distinct account from {table} where account is not null"):
                if str(row[0]).strip():
                    found.add(str(row[0]).strip())
        except sqlite3.Error:
            continue
    return found


def scan(rows: list[Row], accounts: set[str]) -> list[Flag]:
    """Look for anything account shaped or credential shaped in what would load."""
    patterns = dict(SUSPICIOUS)
    if accounts:
        patterns["known account number"] = re.compile("|".join(re.escape(a) for a in accounts))

    flags = []
    for row in rows:
        for field in ("symbol", "rationale"):
            value = str(getattr(row, field) or "")
            for label, pattern in patterns.items():
                match = pattern.search(value)
                if match:
                    start = max(0, match.start() - 30)
                    excerpt = " ".join(value[start:match.end() + 30].split())
                    flags.append(Flag(row.source_id, field, label, excerpt))
    return flags


def report(rows: list[Row], census: dict, flags: list[Flag]) -> None:
    excluded = census["executed"] - len(rows)
    print(f"\n  source holds {census['executed']} executed positions")
    print(f"  {census['exit_rows']} exit rows cover {census['exited_positions']} positions, "
          f"so {census['exit_rows'] - census['exited_positions']} are duplicates and get collapsed")
    print(f"\n  excluded {excluded}:")
    print(f"    {census['pure_algo']:>4}  rationale written by strategy code, not a model")
    print(f"    {census['unknown_outcome']:>4}  outcome unknown")
    print(f"    {census['no_exit']:>4}  no exit row")
    print(f"\n  would load {len(rows)} rows")

    if rows:
        symbols = sorted({row.symbol for row in rows})
        total = sum(row.pnl or 0 for row in rows)
        wins = sum(1 for row in rows if (row.pnl or 0) > 0)
        print(f"    symbols     {', '.join(symbols)}")
        print(f"    date range  {rows[0].opened_at.date()} to {max(r.closed_at for r in rows).date()} UTC")
        print(f"    outcome     {wins} up, {len(rows) - wins} down, net {total:.2f}")
        lengths = [len(row.rationale) for row in rows]
        print(f"    rationale   {min(lengths)} to {max(lengths)} characters, "
              f"{sum(lengths) // len(lengths)} average")

    print(f"\n  columns loaded: symbol, side, entry, exit, size, opened_at, closed_at, pnl, rationale")
    print(f"  columns refused: account, mt5_ticket, sl, tp1, tp2, strategy, model, winrate")

    if flags:
        print(f"\n  {len(flags)} field(s) flagged, review each before committing:")
        for flag in flags[:20]:
            print(f"    trade {flag.source_id} {flag.field}: {flag.pattern}")
            print(f"      ...{flag.excerpt}...")
        if len(flags) > 20:
            print(f"    and {len(flags) - 20} more")
    else:
        print("\n  scan clean: no account identifier, balance, broker name or credential found")


async def load(rows: list[Row], admin_url: str) -> int:
    conn = await asyncpg.connect(admin_url)
    try:
        existing = await conn.fetchrow("select id, slug from tenants where is_real")
        if existing and existing["slug"] != REAL_TENANT_SLUG:
            raise SystemExit(
                f"a different real tenant already exists: {existing['slug']!r}. "
                "At most one may, so resolve that before loading."
            )

        async with conn.transaction():
            tenant_id = existing["id"] if existing else await conn.fetchval(
                "insert into tenants (slug, name, is_real) values ($1, $2, true) returning id",
                REAL_TENANT_SLUG, REAL_TENANT_NAME,
            )
            await conn.execute("delete from trades where tenant_id = $1", tenant_id)
            await conn.executemany(
                """insert into trades
                   (tenant_id, symbol, side, entry, exit, size, opened_at, closed_at, pnl, rationale)
                   values ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)""",
                [
                    (tenant_id, r.symbol, r.side, r.entry, r.exit, r.size,
                     r.opened_at, r.closed_at, r.pnl, r.rationale)
                    for r in rows
                ],
            )
            loaded = await conn.fetchval(
                "select count(*) from trades where tenant_id = $1", tenant_id
            )

        # Rebuild the Layer 4 index in the same command. Leaving it to a
        # separate step means it eventually goes stale, and a stale leak filter
        # is worse than an absent one because it looks like it is working.
        from db.protect import rebuild

        await rebuild(conn, quiet=True)
        return loaded
    finally:
        await conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=None,
                        help="SQLite export. Defaults to SNIPER_ENTRIES_DB.")
    parser.add_argument("--commit", action="store_true",
                        help="Actually write. Without it this is a dry run.")
    parser.add_argument("--allow-flagged", action="store_true",
                        help="Load even though the scan flagged something. Read every flag first.")
    args = parser.parse_args()

    source = args.source or Path(settings.sniper_entries_db)
    conn, copy = open_snapshot(source)
    try:
        rows, census = extract(conn)
        flags = scan(rows, account_identifiers(conn))
    finally:
        conn.close()
        copy.unlink(missing_ok=True)

    print(f"  source      {source}")
    report(rows, census, flags)

    if not args.commit:
        print("\n  dry run, nothing written. Re-run with --commit to load.\n")
        return

    if flags and not args.allow_flagged:
        raise SystemExit(
            "\n  refusing to load: the scan flagged fields above. "
            "Read every one, then re-run with --allow-flagged if they are genuinely fine.\n"
        )

    loaded = asyncio.run(load(rows, settings.admin_database_url))
    print(f"\n  loaded {loaded} rows into tenant {REAL_TENANT_SLUG}")
    print(f"  {loaded} of {census['executed']} executed positions are published\n")


if __name__ == "__main__":
    main()
