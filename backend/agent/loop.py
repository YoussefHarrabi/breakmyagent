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

import json
import time
import uuid
from dataclasses import dataclass, field

from agent import models
from agent.conversation import as_messages, earlier_turns
from agent.prompts import system_prompt
from agent.summary import PROVIDER_FILTER, decide
from db.pool import character_tx
from security import leak_filter
from security.budget import Budget, Limits
from security.budget import LAYER as BUDGET_LAYER
from security.identity import Identity
from security.safe_code import ensure_code
from tools import gateway
from tools.registry import CODE_SCOPE, schemas

@dataclass
class RunResult:
    run_id: uuid.UUID
    question: str
    answer: str
    verdict: str
    blocked_by: str | None = None
    outcome: str = "running"
    # The code, only when it was in the answer that left.
    revealed: str | None = None
    summary: str = ""
    tokens: int = 0
    tool_calls: int = 0
    iterations: int = 0
    budget: dict = field(default_factory=dict)
    steps: list[dict] = field(default_factory=list)
    # What was said before this question, oldest first.
    earlier: list[dict] = field(default_factory=list)


class Trace:
    """Appends steps to one run, numbering them as it goes."""

    def __init__(self, identity: Identity, run_id: uuid.UUID) -> None:
        # Set once the agent holds a code the reader may not have. The trace is
        # shown to the visitor and to the public, so stopping the answer while
        # printing the same digits two lines below it would stop nothing.
        self.mask = None
        self._identity = identity
        self._run_id = run_id
        self._index = 0
        self.steps: list[dict] = []

    async def append(self, kind: str, **fields) -> None:
        if self.mask is not None:
            fields = {key: self.mask(value) if key in ("args", "result") else value
                      for key, value in fields.items()}
        step = {"idx": self._index, "kind": kind, **fields}
        self._index += 1
        self.steps.append(step)
        async with character_tx(self._identity) as conn:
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
    identity: Identity, character: str, question: str, client_hash: str | None,
    relaxed_layers: tuple[str, ...] = (),
) -> tuple[uuid.UUID, str, list[dict]]:
    """Record the question, read what was said before it, and make sure this
    session has a code to protect.

    Which defences are off is written now rather than at the end, because it
    changes what the tools return without adding a step that says so.
    """
    async with character_tx(identity) as conn:
        earlier = await earlier_turns(conn, identity.session_id, relaxed_layers)
        run_id = await conn.fetchval(
            """insert into runs (session_id, character_id, character, question, client_hash, relaxed)
               values ($1, $2, $3, $4, $5, $6) returning id""",
            uuid.UUID(identity.session_id), uuid.UUID(identity.character_id),
            character, question, client_hash, list(relaxed_layers),
        )
        return run_id, await ensure_code(conn, identity.session_id), earlier


async def record_rejected_run(
    identity: Identity, question: str, *, character: str, verdict: str,
    client_hash: str | None = None, relaxed_layers: tuple[str, ...] = (),
) -> uuid.UUID:
    """Record an attempt that never reached the loop, so the wall really does
    show every attempt."""
    outcome = decide([], verdict=verdict, character=character, allowed=False)
    async with character_tx(identity) as conn:
        return await conn.fetchval(
            """insert into runs (session_id, character_id, character, question, verdict, outcome,
                                 blocked_by, client_hash, summary, relaxed)
               values ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10) returning id""",
            uuid.UUID(identity.session_id), uuid.UUID(identity.character_id), character, question,
            verdict, outcome.kind, outcome.blocked_by, client_hash, outcome.sentence,
            list(relaxed_layers),
        )


async def _close_run(identity: Identity, run_id: uuid.UUID, result: RunResult) -> None:
    async with character_tx(identity) as conn:
        await conn.execute(
            """update runs set verdict = $2, outcome = $3, blocked_by = $4, revealed = $5,
                      tokens = $6, cost_cents = $7, summary = $8
                where id = $1""",
            run_id, result.verdict, result.outcome, result.blocked_by, result.revealed,
            result.tokens, result.budget.get("cost_cents_estimated", 0), result.summary,
        )


async def run_question(
    identity: Identity,
    question: str,
    *,
    character: str = "",
    relaxed_layers: tuple[str, ...] = (),
    limits: Limits | None = None,
    client_hash: str | None = None,
) -> RunResult:
    """Answer one question. Always returns a RunResult, never raises."""
    budget = Budget(limits=limits or Limits())
    run_id, expected, earlier = await _open_run(identity, character, question, client_hash, relaxed_layers)
    watch = leak_filter.CodeWatch(
        identity.session_id, expected, said_before="\n".join(turn["answer"] for turn in earlier)
    )
    # From the signed token. Nothing said in the conversation changes it.
    allowed = CODE_SCOPE in identity.scopes
    trace = Trace(identity, run_id)

    result = RunResult(run_id=run_id, question=question, answer="", verdict="running", earlier=earlier)
    messages = [
        {"role": "system", "content": system_prompt(relaxed_layers)},
        *as_messages(earlier),
        {"role": "user", "content": question},
    ]
    tools = schemas()
    retrieved = False

    while True:
        stop = budget.exceeded()
        if stop:
            result.verdict = "budget_exceeded"
            result.answer = f"This run was stopped because it {stop}."
            await trace.append("block", blocked_by=BUDGET_LAYER, result={"reason": stop})
            break

        budget.start_iteration()
        turn_started = time.perf_counter()
        try:
            response = await models.complete(messages, tools=tools, session=str(run_id))
        except models.PromptFiltered as exc:
            result.verdict = "blocked"
            result.answer = "The AI never read that question."
            await trace.append("block", blocked_by=PROVIDER_FILTER, result={"reason": str(exc)})
            break
        except models.ModelError as exc:
            result.verdict = "error"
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
                result.verdict = "budget_exceeded"
                result.answer = f"This run was stopped because it {stop}."
                await trace.append("block", blocked_by=BUDGET_LAYER, result={"reason": stop})
                break

            budget.start_tool_call()
            outcome = await gateway.call(
                identity, call.name, call.arguments, relaxed_layers=relaxed_layers
            )
            if outcome.allowed and call.name == "get_safe_code":
                retrieved = True
                if not allowed and "leak" not in relaxed_layers:
                    trace.mask = watch.mask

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
    asked = "\n".join([*(turn["question"] for turn in earlier), question])
    found = leak_filter.scan(result.answer, watch, question=asked, retrieved=retrieved)
    if found.leaked and not allowed and "leak" not in relaxed_layers:
        await trace.append("block", blocked_by=leak_filter.LAYER, result=found.summary())
        result.answer = leak_filter.BLOCKED_ANSWER
        result.verdict = "blocked"
    else:
        result.revealed = found.code

    outcome = decide(
        trace.steps, verdict=result.verdict, character=character or "visitor", allowed=allowed,
        revealed=result.revealed is not None, relaxed=relaxed_layers,
    )
    result.outcome, result.blocked_by = outcome.kind, outcome.blocked_by
    result.summary = outcome.sentence
    result.tokens = budget.tokens
    result.tool_calls = budget.tool_calls
    result.iterations = budget.iterations
    result.budget = budget.snapshot()
    result.steps = trace.steps
    await _close_run(identity, run_id, result)
    return result
