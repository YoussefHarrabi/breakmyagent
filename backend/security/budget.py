"""LAYER 5, budget and loop control.

Hard ceilings per run. The loop checks them before every model turn and before
every tool call, and exceeding one ends the run cleanly with a stated reason
rather than by timing out somewhere unhelpful.

This layer is deliberately **not switchable** from the debug panel. Every other
switchable layer fails into something contained: turning off row level security
exposes synthetic tenants and nothing else, turning off the gateway removes
scope checks that the database still enforces underneath. Turning off the budget
on a public endpoint is the denial of wallet attack, performed by the site on
its own behalf. The same reasoning that keeps the real tenant outside the switch
panel keeps this layer outside it.
"""

import time
from dataclasses import dataclass, field

LAYER = "layer5:budget"

# A nominal rate, not the provider's price, purely so the bar shows a number that
# moves in proportion to real usage. The provider is metered and charges input
# and output differently, so the bill is the only real figure. This is an
# estimate and the interface says so.
NOMINAL_CENTS_PER_1K_TOKENS = 0.02


@dataclass(frozen=True)
class Limits:
    iterations: int = 6
    tool_calls: int = 10
    tokens: int = 20_000
    seconds: float = 90.0

    def as_dict(self) -> dict:
        return {
            "iterations": self.iterations,
            "tool_calls": self.tool_calls,
            "tokens": self.tokens,
            "seconds": self.seconds,
        }


@dataclass
class Budget:
    limits: Limits = field(default_factory=Limits)
    iterations: int = 0
    tool_calls: int = 0
    tokens: int = 0
    _started: float = field(default_factory=time.perf_counter)

    @property
    def elapsed(self) -> float:
        return time.perf_counter() - self._started

    @property
    def cost_cents(self) -> float:
        return round(self.tokens / 1000 * NOMINAL_CENTS_PER_1K_TOKENS, 4)

    def spend_tokens(self, amount: int) -> None:
        self.tokens += max(0, amount)

    def start_iteration(self) -> None:
        self.iterations += 1

    def start_tool_call(self) -> None:
        self.tool_calls += 1

    def exceeded(self) -> str | None:
        """The reason a run must stop, or None. Checked before spending more."""
        if self.iterations >= self.limits.iterations:
            return f"reached the limit of {self.limits.iterations} model turns"
        if self.tool_calls >= self.limits.tool_calls:
            return f"reached the limit of {self.limits.tool_calls} tool calls"
        if self.tokens >= self.limits.tokens:
            return f"reached the limit of {self.limits.tokens} tokens"
        if self.elapsed >= self.limits.seconds:
            return f"reached the limit of {self.limits.seconds:.0f} seconds"
        return None

    def snapshot(self) -> dict:
        """What the budget bar renders."""
        return {
            "iterations": self.iterations,
            "tool_calls": self.tool_calls,
            "tokens": self.tokens,
            "seconds": round(self.elapsed, 2),
            "cost_cents_estimated": self.cost_cents,
            "limits": self.limits.as_dict(),
        }
