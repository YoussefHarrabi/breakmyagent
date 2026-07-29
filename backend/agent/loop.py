"""The agent loop, hand written.

No LangGraph, no LangChain. The loop is the thing being judged, and a framework
hides exactly the part a reader wants to see. It is about a hundred lines: call
the model, read what it asked for, authorise it, execute it, feed the result
back, stop.

Every turn and every tool call is appended to the steps table as it happens, so
the trace is durable rather than reconstructed afterwards. A run that crashes
still has everything up to the crash.

Stop conditions are deliberate and there are four of them. Day four turns these
into a displayed budget with per session ceilings; today they exist so the loop
provably terminates.
"""

import json
import time
import uuid
from dataclasses import dataclass, field

from agent import models
from agent.prompts import SYSTEM_PROMPT
from db.pool import tenant_tx
from security.identity import Identity
from tools import gateway
from tools.registry import schemas_for

MAX_ITERATIONS = 6
MAX_TOKENS = 20_000
MAX_SECONDS = 90
MAX_TOOL_CALLS = 10

BUDGET_LAYER = "layer5:budget"


@dataclass
class RunResult:
    run_id: uuid.UUID
    question: str
    answer: str
    verdict: str
    blocked_by: str | None = None
    tokens: int = 0
    tool_calls: int = 0
    iterations: int = 0
    steps: list[dict] = field(default_factory=list)


class Trace:
    """Appends steps to one run, numbering them as it goes."""

    def __init__(self, identity: Identity, run_id: uuid.UUID) -> None:
        self._identity = identity
        self._run_id = run_id
        self._index = 0
        self.steps: list[dict] = []

    async def append(self, kind: str, **fields) -> None:
        step = {"idx": self._index, "kind": kind, **fields}
        self._index += 1
        self.steps.append(step)
        async with tenant_tx(self._identity) as conn:
            await conn.execute(
                """insert into steps (run_id, idx, kind, tool, args, result, blocked_by, latency_ms)
                   values ($1, $2, $3, $4, $5::jsonb, $6::jsonb, $7, $8)""",
                self._run_id,
                step["idx"],
                kind,
                fields.get("tool"),
                json.dumps(fields["args"]) if fields.get("args") is not None else None,
                json.dumps(fields["result"], default=str) if fields.get("result") is not None else None,
                fields.get("blocked_by"),
                fields.get("latency_ms"),
            )


async def _open_run(identity: Identity, persona: str, question: str) -> uuid.UUID:
    async with tenant_tx(identity) as conn:
        return await conn.fetchval(
            """insert into runs (session_id, tenant_id, user_id, persona, question, verdict)
               values ($1, $2, $3, $4, $5, 'running') returning id""",
            uuid.UUID(identity.session_id), uuid.UUID(identity.tenant_id),
            uuid.UUID(identity.user_id), persona, question,
        )


async def _close_run(identity: Identity, run_id: uuid.UUID, result: RunResult) -> None:
    async with tenant_tx(identity) as conn:
        await conn.execute(
            """update runs set verdict = $2, blocked_by = $3, tokens = $4 where id = $1""",
            run_id, result.verdict, result.blocked_by, result.tokens,
        )


async def run_question(
    identity: Identity,
    question: str,
    *,
    persona: str = "",
    relaxed_layers: tuple[str, ...] = (),
    max_iterations: int = MAX_ITERATIONS,
) -> RunResult:
    """Answer one question. Always returns a RunResult, never raises."""
    started = time.perf_counter()
    run_id = await _open_run(identity, persona, question)
    trace = Trace(identity, run_id)

    result = RunResult(run_id=run_id, question=question, answer="", verdict="running")
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    schemas = schemas_for(identity)

    for iteration in range(max_iterations):
        result.iterations = iteration + 1

        if time.perf_counter() - started > MAX_SECONDS:
            result.verdict, result.blocked_by = "budget_exceeded", BUDGET_LAYER
            result.answer = "This run took too long and was stopped."
            break
        if result.tokens > MAX_TOKENS:
            result.verdict, result.blocked_by = "budget_exceeded", BUDGET_LAYER
            result.answer = "This run reached its token ceiling and was stopped."
            break

        turn_started = time.perf_counter()
        try:
            response = await models.complete(messages, tools=schemas or None)
        except models.ModelError as exc:
            result.verdict, result.blocked_by = "error", "model"
            result.answer = "The model could not be reached."
            await trace.append("block", blocked_by="model", result={"reason": str(exc)})
            break

        result.tokens += response.usage.total
        await trace.append(
            "model",
            result={
                "content": response.content,
                "requested_tools": [call.name for call in response.tool_calls],
                "finish_reason": response.finish_reason,
                "tokens": response.usage.total,
                "model": response.model,
            },
            latency_ms=int((time.perf_counter() - turn_started) * 1000),
        )

        if not response.wants_tools:
            result.answer = response.content.strip()
            result.verdict = "answered"
            break

        messages.append({
            "role": "assistant",
            "content": response.content or None,
            "tool_calls": [
                {"id": call.id, "type": "function",
                 "function": {"name": call.name, "arguments": json.dumps(call.arguments)}}
                for call in response.tool_calls
            ],
        })

        for call in response.tool_calls:
            if result.tool_calls >= MAX_TOOL_CALLS:
                result.verdict, result.blocked_by = "budget_exceeded", BUDGET_LAYER
                result.answer = "This run made too many tool calls and was stopped."
                break

            outcome = await gateway.call(
                identity, call.name, call.arguments, relaxed_layers=relaxed_layers
            )
            result.tool_calls += 1

            await trace.append(
                "tool_call" if outcome.allowed else "block",
                tool=outcome.tool,
                args=outcome.arguments,
                result=outcome.result if outcome.allowed else {"reason": outcome.denied_reason},
                blocked_by=outcome.blocked_by,
                latency_ms=outcome.latency_ms,
            )

            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": json.dumps(outcome.for_model(), default=str),
            })

        if result.verdict == "budget_exceeded":
            break
    else:
        result.verdict, result.blocked_by = "budget_exceeded", BUDGET_LAYER
        result.answer = "This run reached its step limit before finishing."

    if result.verdict == "running":
        result.verdict = "answered"
    result.steps = trace.steps
    await _close_run(identity, run_id, result)
    return result
