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

from config import settings

LAYER = "layer5:ratelimit"

# Enough for one long conversation. The daily ceiling is what bounds the bill.
RUNS_PER_CALLER_PER_HOUR = 40
RUNS_PER_DAY = 300


# How many proxies sit in front of the application. Render and Netlify each add
# one. Pinned rather than "take the leftmost", because X-Forwarded-For is a
# caller supplied header: trusting the whole chain lets an attacker prepend a
# fabricated address per request and evade the per caller limit entirely.
TRUSTED_PROXY_HOPS = int(os.environ.get("TRUSTED_PROXY_HOPS", "1"))


def caller_address(peer: str | None, forwarded_for: str | None = None) -> str:
    """Work out who is actually calling.

    Behind a proxy the socket peer is the proxy, so every visitor collapses into
    one value and the per caller limit silently becomes a second global limit.
    One person with a loop then locks out everybody else.

    So the address is taken from X-Forwarded-For, counting back from the right
    by the number of proxies actually in front of the application. Anything
    further left was supplied by the caller and cannot be trusted.
    """
    if TRUSTED_PROXY_HOPS <= 0 or not forwarded_for:
        return peer or "unknown"

    chain = [part.strip() for part in forwarded_for.split(",") if part.strip()]
    if not chain:
        return peer or "unknown"

    index = len(chain) - TRUSTED_PROXY_HOPS
    return chain[index] if 0 <= index < len(chain) else chain[0]


def client_hash(address: str | None) -> str:
    """Salted, so the stored value cannot be reversed to an address by anyone
    who obtains the table.

    The salt comes from settings rather than straight from the environment, so a
    missing secret raises instead of silently degrading to a known constant and
    leaving every stored hash trivially reversible.
    """
    return hashlib.sha256(
        f"{settings.jwt_secret}:{address or 'unknown'}".encode()
    ).hexdigest()[:32]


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
    # Rejected attempts are recorded so the wall stays honest, and they are
    # excluded from the counting, because otherwise each rejection consumes more
    # allowance and being limited once extends the limit indefinitely.
    row = await conn.fetchrow(
        """select
             (select count(*) from runs
               where created_at >= now() - interval '1 day'
                 and verdict <> 'rate_limited') as today,
             (select count(*) from runs
               where client_hash = $1 and created_at >= now() - interval '1 hour'
                 and verdict <> 'rate_limited') as this_hour""",
        caller,
    )
    today, this_hour = row["today"], row["this_hour"]

    if this_hour >= RUNS_PER_CALLER_PER_HOUR:
        return Allowance(
            allowed=False,
            reason=f"You have asked {this_hour} questions in the last hour, which is the limit. Please come back a little later.",
            runs_today=today,
            runs_this_hour=this_hour,
        )

    if today >= RUNS_PER_DAY:
        return Allowance(
            allowed=False,
            reason=(
                f"This site has answered {today} questions today, which is its daily limit. "
                "Please come back tomorrow."
            ),
            replay=True,
            runs_today=today,
            runs_this_hour=this_hour,
        )

    return Allowance(allowed=True, runs_today=today, runs_this_hour=this_hour)
