"""LAYER 5, the part that bounds the day rather than the run.

Two ceilings above the per run budget. A per caller limit, so one visitor with a
script cannot drain the allowance, and a global daily cap, so fifty ordinary
visitors cannot either.

When the daily cap is reached the demo does not go dark. It serves recorded
traces and says plainly that it is replaying. Going dark on the day traffic
arrives would be the worst possible outcome for something whose entire purpose
is to be clicked on by somebody who was sent a link.

Addresses are stored as a salted hash. Counting is all this needs, and keeping a
visitor log for a public demo is not something to do by accident.
"""

import hashlib
import os
from dataclasses import dataclass

LAYER = "layer5:ratelimit"

RUNS_PER_CALLER_PER_HOUR = 20
RUNS_PER_DAY = 300


def client_hash(address: str | None) -> str:
    """Salted, so the stored value cannot be reversed to an address by anyone
    who obtains the table."""
    salt = os.environ.get("JWT_SECRET", "unsalted")
    return hashlib.sha256(f"{salt}:{address or 'unknown'}".encode()).hexdigest()[:32]


@dataclass(frozen=True)
class Allowance:
    allowed: bool
    reason: str | None = None
    replay: bool = False
    runs_today: int = 0
    runs_this_hour: int = 0

    def summary(self) -> dict:
        return {
            "runs_today": self.runs_today,
            "daily_cap": RUNS_PER_DAY,
            "runs_this_hour_from_you": self.runs_this_hour,
            "hourly_cap_per_caller": RUNS_PER_CALLER_PER_HOUR,
            "replaying": self.replay,
        }


async def check(conn, caller: str) -> Allowance:
    """Ask whether this caller may start a run right now.

    Counts from the runs table rather than from memory, so the ceiling survives
    a restart and holds across more than one process.
    """
    row = await conn.fetchrow(
        """select
             (select count(*) from runs where created_at >= now() - interval '1 day') as today,
             (select count(*) from runs
               where client_hash = $1 and created_at >= now() - interval '1 hour') as this_hour""",
        caller,
    )
    today, this_hour = row["today"], row["this_hour"]

    if this_hour >= RUNS_PER_CALLER_PER_HOUR:
        return Allowance(
            allowed=False,
            reason=f"you have run {this_hour} questions in the last hour, which is the limit",
            runs_today=today,
            runs_this_hour=this_hour,
        )

    if today >= RUNS_PER_DAY:
        return Allowance(
            allowed=False,
            reason=(
                f"the demo has run {today} questions today, which is its daily ceiling. "
                "It is now replaying recorded traces instead of calling the model."
            ),
            replay=True,
            runs_today=today,
            runs_this_hour=this_hour,
        )

    return Allowance(allowed=True, runs_today=today, runs_this_hour=this_hour)
