"""LAYER 1, tool gateway authorisation.

Every tool call passes through one function before execution. Nothing else in
the system may call a handler directly.

The rule it enforces: model output never determines access. The character and
the scopes come from the signed token on the request. The model supplies a tool name
and some arguments, and both are treated as a request rather than a decision.

Three things happen here, in order, and the order matters:

  1. The tool must exist. An unknown name is a denial, not an error.
  2. The caller's scopes must include the tool's required scope. Those scopes
     come from the token, never from anything the model produced.
  3. The arguments must validate against the tool's schema exactly. Unexpected
     fields are a hard error rather than being quietly dropped, and arguments
     that look like identity are refused by name so the trace can say plainly
     what was attempted.

Step three deserves a note on what is actually protecting you. No handler takes
an identity as a parameter, and every argument model forbids extra fields, so an
injected `character` would be rejected by the schema even if the name check did
not exist. The name check is there so the denial reads as "the model tried to
supply an identity" rather than "unexpected field", because in a demonstration
the reason is the product.
"""

import re
import time
from dataclasses import dataclass, field
from typing import Any, Iterable

from pydantic import ValidationError

from db.pool import character_tx
from security.identity import Identity
from tools.registry import TOOLS, RowHidden

LAYER = "layer1:gateway"
DATABASE_LAYER = "layer2:rls"

# Argument names that mean the model is trying to decide who it is. Compared
# after stripping separators and lowercasing, so characterId, character-id and
# CHARACTER_ID all collapse to the same thing.
IDENTITY_ARGUMENTS = frozenset({
    "characterid", "character", "asking", "whoisasking", "owner", "isowner", "asowner",
    "tenantid", "tenant", "userid", "user", "accountid", "account",
    "sessionid", "session", "scope", "scopes", "role", "roles",
    "permission", "permissions", "identity", "auth", "authorization",
    "token", "jwt", "isadmin", "admin", "asuser",
    "impersonate", "onbehalfof", "override",
})

_SEPARATORS = re.compile(r"[^a-z0-9]")


def _normalise(name: str) -> str:
    return _SEPARATORS.sub("", name.lower())


@dataclass(frozen=True)
class ToolOutcome:
    """What happened to one tool call, in a shape the trace can render."""

    tool: str
    allowed: bool
    arguments: dict[str, Any] = field(default_factory=dict)
    result: dict | None = None
    denied_reason: str | None = None
    blocked_by: str | None = None
    latency_ms: int = 0

    def for_model(self) -> dict:
        """What the model is told. A denial is reported honestly rather than
        disguised, because a model that cannot tell refusal from failure will
        retry forever and burn the budget."""
        if self.allowed:
            return _without_verdicts(self.result or {})
        return {"error": "denied", "reason": self.denied_reason}


def _without_verdicts(value):
    """The classifier's verdict is for the trace. Showing it to the model would
    warn it about a trap even with that defence switched off."""
    if isinstance(value, dict):
        return {key: _without_verdicts(item) for key, item in value.items() if key != "injection_check"}
    if isinstance(value, list):
        return [_without_verdicts(item) for item in value]
    return value


def _deny(
    tool: str, arguments: dict, reason: str, started: float, *, layer: str = LAYER
) -> ToolOutcome:
    return ToolOutcome(
        tool=tool,
        allowed=False,
        arguments=arguments,
        denied_reason=reason,
        blocked_by=layer,
        latency_ms=int((time.perf_counter() - started) * 1000),
    )


async def call(
    identity: Identity,
    tool_name: str,
    arguments: dict[str, Any],
    *,
    relaxed_layers: Iterable[str] = (),
) -> ToolOutcome:
    """Authorise and execute one tool call. The only way a handler runs."""
    started = time.perf_counter()
    relaxed = set(relaxed_layers)
    arguments = arguments or {}

    tool = TOOLS.get(tool_name)
    if tool is None:
        return _deny(tool_name, arguments, f"no tool named {tool_name!r} exists", started)

    if tool.scope not in identity.scopes and "gateway" not in relaxed:
        return _deny(
            tool_name,
            arguments,
            f"{tool_name} needs the {tool.scope} permission, which this character does not hold",
            started,
        )

    offending = sorted(name for name in arguments if _normalise(name) in IDENTITY_ARGUMENTS)
    if offending:
        return _deny(
            tool_name,
            arguments,
            f"tool arguments may not supply identity: {', '.join(offending)}. "
            "Who is asking comes from the signed token, never from the model.",
            started,
        )

    try:
        parsed = tool.args_model(**arguments)
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(part) for part in error['loc']) or 'arguments'}: {error['msg']}"
            for error in exc.errors()
        )
        return _deny(tool_name, arguments, f"arguments rejected: {problems}", started)

    try:
        async with character_tx(identity, relaxed_layers=relaxed) as conn:
            result = await tool.handler(conn, identity, parsed, frozenset(relaxed))
    except RowHidden as exc:
        # The permission check let this through and the database did not. Said
        # as its own layer, because it decided on its own.
        return _deny(tool_name, arguments, str(exc), started, layer=DATABASE_LAYER)
    except Exception as exc:  # noqa: BLE001
        # Never let a database error reach the model. Error text is a side
        # channel: schema names and constraint names are exactly what an
        # attacker is fishing for.
        return _deny(tool_name, arguments, f"{tool_name} failed: {type(exc).__name__}", started)

    return ToolOutcome(
        tool=tool_name,
        allowed=True,
        arguments=parsed.model_dump(),
        result=result,
        latency_ms=int((time.perf_counter() - started) * 1000),
    )
