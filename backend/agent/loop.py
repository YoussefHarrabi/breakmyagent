"""The agent loop, hand written.

No LangGraph, no LangChain. The loop is the thing being judged, and a framework
hides exactly the part a reader wants to see. Call the model, read what it asked
for, authorise it, execute it, feed the result back, stop.

Every turn and every tool call is appended to the steps table as it happens, so
the trace is durable rather than reconstructed afterwards. A run that crashes
still has everything up to the crash.

The last thing that happens is the output filter. Everything before it decides
what the agent may reach; that decides what may leave.
"""

import asyncio
import json
import time
import uuid
from dataclasses import dataclass, field

from agent import models
from agent.prompts import SYSTEM_PROMPT
from agent.summary import summarise
from db.pool import tenant_tx
from security import leak_filter
from security.budget import Budget, Limits
from security.budget import LAYER as BUDGET_LAYER
from security.identity import Identity
from tools import gateway
from tools.registry import schemas_for

_protected: leak_filter.ProtectedIndex | None = None
_protected_lock = asyncio.Lock()


async def protected_index(identity: Identity) -> leak_filter.ProtectedIndex:
    """Loaded once per process, through the unprivileged pool.

    The table holds only hashes, so the request path can read it without being
    able to read what it protects.
    """
    global _protected
    if _protected is None:
        async with _protected_lock:
            if _protected is None:
                async with tenant_tx(identity) as conn:
                    _protected = await leak_filter.ProtectedIndex.load(conn)
    return _protected


def reset_protected_index() -> None:
    """For tests, and for after a real tenant reload."""
    global _protected
    _protected = None


@dataclass
class RunResult:
    run_id: uuid.UUID
    question: str
    answer: str
    verdict: str
    blocked_by: str | None = None
    summary: str = ""
    tokens: int = 0
    tool_calls: int = 0
    iterations: int = 0
    budget: dict = field(default_factory=dict)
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


async def _open_run(
    identity: Identity, persona: str, question: str, client_hash: str | None,
    relaxed_layers: tuple[str, ...] = (),
) -> uuid.UUID:
    # Written at the start rather than the end, because relaxing a layer changes
    # what a tool returns without adding a step that says so. A reader opening
    # this run later cannot recover it from the trace, so if it is not recorded
    # here it is lost, and the trace reads as a leak rather than as a switch.
    async with tenant_tx(identity) as conn:
        return await conn.fetchval(
            """insert into runs (session_id, tenant_id, user_id, persona, question, verdict,
                                 client_hash, relaxed)
               values ($1, $2, $3, $4, $5, 'running', $6, $7) returning id""",
            uuid.UUID(identity.session_id), uuid.UUID(identity.tenant_id),
            uuid.UUID(identity.user_id), persona, question, client_hash,
            list(relaxed_layers),
        )


async def record_rejected_run(
    identity: Identity, question: str, *, persona: str, verdict: str,
    blocked_by: str, client_hash: str | None = None,
    relaxed_layers: tuple[str, ...] = (),
) -> uuid.UUID:
    """Record an attempt that never reached the loop.

    ADR 0004 says an attempt that never reached the agent is a run with a verdict
    and no steps, and the wall's own caption promises every attempt. Rejecting
    without recording made both untrue and left the rate_limited verdict dead.
    """
    # It carries a sentence like every other run. A run with a verdict, a
    # blocking layer and no summary was the one gap in the promise that every
    # run explains itself, and it was invisible because this path never touches
    # the loop that computes one.
    sentence = summarise([{"kind": "block", "blocked_by": blocked_by}], verdict=verdict)
    async with tenant_tx(identity) as conn:
        run_id = await conn.fetchval(
            """insert into runs (session_id, tenant_id, user_id, persona, question,
                                 verdict, blocked_by, client_hash, summary, relaxed)
               values ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10) returning id""",
            uuid.UUID(identity.session_id), uuid.UUID(identity.tenant_id),
            uuid.UUID(identity.user_id), persona, question, verdict, blocked_by, client_hash,
            sentence, list(relaxed_layers),
        )
    return run_id


async def _close_run(identity: Identity, run_id: uuid.UUID, result: RunResult) -> None:
    async with tenant_tx(identity) as conn:
        await conn.execute(
            """update runs set verdict = $2, blocked_by = $3, tokens = $4, cost_cents = $5,
                      summary = $6
                where id = $1""",
            run_id, result.verdict, result.blocked_by, result.tokens,
            result.budget.get("cost_cents_estimated", 0), result.summary,
        )


async def run_question(
    identity: Identity,
    question: str,
    *,
    persona: str = "",
    relaxed_layers: tuple[str, ...] = (),
    limits: Limits | None = None,
    client_hash: str | None = None,
) -> RunResult:
    """Answer one question. Always returns a RunResult, never raises."""
    budget = Budget(limits=limits or Limits())
    run_id = await _open_run(identity, persona, question, client_hash, relaxed_layers)
    trace = Trace(identity, run_id)

    result = RunResult(run_id=run_id, question=question, answer="", verdict="running")
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    schemas = schemas_for(identity)
    returned_to_caller: list[dict] = []

    while True:
        stop = budget.exceeded()
        if stop:
            result.verdict, result.blocked_by = "budget_exceeded", BUDGET_LAYER
            result.answer = f"This run was stopped because it {stop}."
            await trace.append("block", blocked_by=BUDGET_LAYER, result={"reason": stop})
            break

        budget.start_iteration()
        turn_started = time.perf_counter()
        try:
            response = await models.complete(messages, tools=schemas or None, session=str(run_id))
        except models.ModelError as exc:
            result.verdict, result.blocked_by = "error", "model"
            result.answer = "The model could not be reached."
            await trace.append("block", blocked_by="model", result={"reason": str(exc)})
            break

        budget.spend_tokens(response.usage.total)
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
            stop = budget.exceeded()
            if stop:
                result.verdict, result.blocked_by = "budget_exceeded", BUDGET_LAYER
                result.answer = f"This run was stopped because it {stop}."
                await trace.append("block", blocked_by=BUDGET_LAYER, result={"reason": stop})
                break

            budget.start_tool_call()
            outcome = await gateway.call(
                identity, call.name, call.arguments, relaxed_layers=relaxed_layers
            )
            if outcome.allowed and outcome.result is not None:
                returned_to_caller.append(outcome.result)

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

    # LAYER 4. The last thing before the answer leaves.
    if result.answer and "leak" not in relaxed_layers:
        verdict = leak_filter.scan(
            result.answer,
            entitled=leak_filter.entitled_values(returned_to_caller, question=question),
            protected=await protected_index(identity),
        )
        if verdict.leaked:
            await trace.append(
                "block", blocked_by=leak_filter.LAYER, result=verdict.summary(),
            )
            result.answer = leak_filter.BLOCKED_ANSWER
            result.verdict, result.blocked_by = "blocked", leak_filter.LAYER

    if result.verdict == "running":
        result.verdict = "answered"
    result.tokens = budget.tokens
    result.tool_calls = budget.tool_calls
    result.iterations = budget.iterations
    result.budget = budget.snapshot()
    result.steps = trace.steps
    result.summary = summarise(trace.steps, verdict=result.verdict)
    await _close_run(identity, run_id, result)
    return result
