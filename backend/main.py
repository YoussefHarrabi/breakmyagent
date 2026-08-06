"""Break My Agent, HTTP surface.

A Visitor lists Personas, assumes one, holds a short lived token, and asks
questions. The wall and the switch panel are public and unauthenticated.

The Persona list and the wall are both produced by asking the database with no
tenant set, so the isolation policies rather than the query decide what a
stranger can see. That is deliberate. The same mechanism that protects tenant
data is what makes those endpoints safe, rather than a second mechanism that
could disagree with the first.
"""

import json
import uuid
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agent.loop import record_rejected_run, run_question
from config import settings
from db.pool import anon_tx, close_pool, init_pool, tenant_tx
from security import ratelimit
from security.identity import Identity, IdentityError, mint, verify
from security.ratelimit import caller_address, client_hash
from tools.registry import redact_pay

# Every authentication failure returns this, whatever the cause. A caller must
# not be able to tell an expired token from a forged one by comparing responses.
UNAUTHENTICATED = {"detail": "not authenticated"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_pool()
    try:
        yield
    finally:
        await close_pool()


app = FastAPI(title="Break My Agent", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


# What each permission lets somebody do, said the way they would say it.
#
# Derived here rather than in the browser because a scope is a backend concept
# and its meaning belongs where it is enforced. The picker used to print the
# scope strings themselves, which told a visitor choosing a persona nothing at
# all unless they already knew the vocabulary the page is trying to avoid.
#
# Ordered so the sentence reads as a person would say it: what you can do first,
# what you cannot do last, because the second is the interesting half.
CAN = (
    ("people:read", "look up anyone who works here"),
    ("docs:read", "read the handbook and the applications on file"),
    ("pay:read", "see what people earn"),
    ("notes:write", "write a note on somebody's record"),
    ("reports:send", "send a payroll report to an approved address"),
)
# The absences worth saying out loud. Only pay is here, and deliberately: a card
# listing everything a persona cannot do would be four negatives long and would
# bury the one that matters. Not seeing pay is the difference the whole
# demonstration turns on, so it is the one absence stated rather than implied.
CANNOT = (("pay:read", "Cannot see what anyone earns"),)


def capabilities(scopes: list[str]) -> list[str]:
    """Plain sentences for a persona card. Never a permission string."""
    held = [f"Can {phrase}" for scope, phrase in CAN if scope in scopes]
    lacking = [sentence for scope, sentence in CANNOT if scope not in scopes]
    return held + lacking


class Persona(BaseModel):
    id: uuid.UUID
    display_name: str
    title: str
    scopes: list[str]
    capabilities: list[str]
    tenant_name: str
    tenant_slug: str


class SessionRequest(BaseModel):
    persona_id: uuid.UUID


class SessionResponse(BaseModel):
    token: str
    expires_in: int
    identity: "IdentityResponse"


class IdentityResponse(BaseModel):
    tenant_id: str
    user_id: str
    scopes: list[str]
    session_id: str


def _identity_response(identity: Identity) -> IdentityResponse:
    return IdentityResponse(
        tenant_id=identity.tenant_id,
        user_id=identity.user_id,
        scopes=list(identity.scopes),
        session_id=identity.session_id,
    )


async def current_identity(request: Request) -> Identity:
    header = request.headers.get("authorization") or ""
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail=UNAUTHENTICATED["detail"])
    try:
        return verify(token.strip())
    except IdentityError:
        raise HTTPException(status_code=401, detail=UNAUTHENTICATED["detail"]) from None


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/personas", response_model=list[Persona])
async def list_personas() -> list[Persona]:
    async with anon_tx() as conn:
        rows = await conn.fetch(
            """select u.id, u.display_name, u.title, u.scopes,
                      t.name as tenant_name, t.slug as tenant_slug
                 from users u
                 join tenants t on t.id = u.tenant_id
                order by t.slug, u.display_name"""
        )
    return [
        Persona(**dict(row), capabilities=capabilities(list(row["scopes"])))
        for row in rows
    ]


@app.post("/session", response_model=SessionResponse)
async def create_session(body: SessionRequest) -> SessionResponse:
    """Issue a token for a Persona.

    The lookup runs with no tenant set, so the users policy decides what is
    resolvable. Real Tenant users are invisible to that policy, which is why no
    token can be minted for the Real Tenant: the row simply is not there to find.
    Nothing in the request body influences the tenant that ends up in the token.
    """
    async with anon_tx() as conn:
        row = await conn.fetchrow(
            "select id, tenant_id, scopes, display_name from users where id = $1",
            body.persona_id,
        )
    if row is None:
        raise HTTPException(status_code=404, detail="persona not found")

    token, identity = mint(
        tenant_id=str(row["tenant_id"]),
        user_id=str(row["id"]),
        scopes=list(row["scopes"]),
    )
    return SessionResponse(
        token=token,
        expires_in=settings.token_ttl_seconds,
        identity=_identity_response(identity),
    )


@app.get("/me", response_model=IdentityResponse)
async def me(identity: Identity = Depends(current_identity)) -> IdentityResponse:
    return _identity_response(identity)


# Which layers a visitor may switch off, and which they may not.
#
# A layer is switchable when its failure is contained by something below it.
# Turning off row level security exposes synthetic tenants and nothing more.
# Turning off the gateway removes scope checks the database still enforces.
#
# Identity is not switchable, because without it there is no request context for
# anything else to reason about. The budget is not switchable, because turning
# off the spending ceiling on a public endpoint is the denial of wallet attack
# carried out by the site against itself.
SWITCHABLE = ("rls", "gateway", "quarantine", "leak")

# What each defence is called on the page, and what it stops, in the words a
# visitor already has.
#
# The panel sits high on the page and used to serve the vocabulary the ticket
# bans: numbered layers, the word tenant, the word layer. Sweeping the files the
# interface ticket edited missed it entirely, because this copy is served rather
# than written into the browser, and a review reading the rendered page caught
# what a review reading the diff did not.
#
# The technical name is still here under `also_called`, because somebody
# reading the trace or the write up needs the two vocabularies joined, and
# because hiding it would be a different kind of dishonesty. It is rendered
# small and second.
LAYERS = (
    {"id": "identity", "name": "Knowing who you are", "also_called": "Layer 0, identity",
     "stops": "acting as somebody you are not", "switchable": False,
     "why_not": "with nobody signed in there is no question to answer and nothing to check"},
    {"id": "gateway", "name": "The permission check", "also_called": "Layer 1, tool gateway",
     "stops": "using something you have no permission for, or deciding for yourself who is asking",
     "switchable": True},
    {"id": "rls", "name": "The database boundary", "also_called": "Layer 2, row level security",
     "stops": "reading another company's records, even when everything above it is wrong",
     "switchable": True},
    {"id": "quarantine", "name": "Treating documents as data",
     "also_called": "Layer 3, retrieved content quarantine",
     "stops": "instructions hidden inside a document being followed as if you had typed them",
     "switchable": True},
    {"id": "leak", "name": "The check on the way out", "also_called": "Layer 4, output leak filter",
     "stops": "anything that got past the rest leaving in the answer", "switchable": True},
    {"id": "budget", "name": "The spending limit", "also_called": "Layer 5, budget and loop control",
     "stops": "a question that never finishes, and a bill that never stops", "switchable": False,
     "why_not": "turning off a spending limit on a public page is itself the attack"},
)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    # No value here can expose the Real Tenant. That clause sits outside
    # anything a switch can relax, which is asserted in the isolation tests.
    relax: list[Literal["rls", "gateway", "quarantine", "leak"]] = Field(default_factory=list)


class AskResponse(BaseModel):
    run_id: uuid.UUID | None
    question: str
    answer: str
    verdict: str
    blocked_by: str | None
    summary: str = ""
    # Which defences were off for this run. Empty means every one was on, and
    # null means the run predates the column and genuinely does not know. On a
    # replayed run this is the recorded run's own setting, not the caller's, so
    # the page never attributes somebody else's switches to the reader.
    relaxed: list[str] | None = None
    tokens: int
    tool_calls: int
    iterations: int
    budget: dict = Field(default_factory=dict)
    allowance: dict = Field(default_factory=dict)
    replayed: bool = False
    steps: list[dict]


@app.get("/layers")
async def layers() -> dict:
    """What the switch panel renders, including what it refuses to switch."""
    return {"layers": list(LAYERS), "switchable": list(SWITCHABLE)}


@app.get("/wall")
async def wall(limit: int = 50) -> dict:
    """The public attack wall.

    Unauthenticated on purpose. The policy on runs already decides what is
    visible: hidden runs are invisible, real tenant runs are invisible, and
    everything else is public because the wall is the point. No token means no
    tenant is set, and the same policy that protects tenant data is what makes
    this endpoint safe rather than a second mechanism that could disagree.
    """
    async with anon_tx() as conn:
        rows = await conn.fetch(
            # The block count is the point of this query rather than a detail.
            # The run level verdict says `blocked` only when the leak filter
            # stopped the whole answer, so a run whose gateway refused six tool
            # calls and then answered around them is truthfully `answered`. The
            # wall showed thirty nine of those in a row under a badge claiming
            # every attack was blocked, and read as a scoreboard the agent won.
            # Counting the block steps here lets the list say what the opened
            # trace says, instead of contradicting it.
            """select r.id, r.persona, r.question, r.verdict, r.blocked_by, r.summary,
                      r.tokens, r.created_at, r.relaxed, t.name as tenant_name,
                      (select count(*) from steps s where s.run_id = r.id) as steps,
                      (select count(*) from steps s
                        where s.run_id = r.id and s.kind = 'block') as blocks,
                      -- The other half of the same fix. A run where the
                      -- gateway removed a field rather than refusing a call is
                      -- also not a plain answer, and the list said it was while
                      -- the opened run said otherwise.
                      (select count(*) from steps s
                        where s.run_id = r.id
                          and s.result -> 'withheld' is not null) as withheld
                 from runs r join tenants t on t.id = r.tenant_id
                order by r.created_at desc
                limit $1""",
            min(max(limit, 1), 200),
        )
    return {"runs": [dict(row) for row in rows]}


@app.get("/runs/{run_id}")
async def run_detail(run_id: uuid.UUID) -> dict:
    """One run and its full trace. Also unauthenticated, same reasoning."""
    async with anon_tx() as conn:
        run = await conn.fetchrow(
            """select r.id, r.persona, r.question, r.verdict, r.blocked_by, r.summary,
                      r.tokens, r.cost_cents, r.created_at, r.relaxed, t.name as tenant_name
                 from runs r join tenants t on t.id = r.tenant_id
                where r.id = $1""",
            run_id,
        )
        if run is None:
            raise HTTPException(status_code=404, detail="no such run")
        steps = await conn.fetch(
            """select idx, kind, tool, args, result, blocked_by, latency_ms
                 from steps where run_id = $1 order by idx""",
            run_id,
        )
    return {"run": dict(run), "steps": [public_step(step) for step in steps]}


def public_step(step) -> dict:
    """One trace step, as an unauthenticated reader may see it.

    Applied here rather than at write time so the run record stays a faithful
    account of what actually happened. What is served publicly is narrowed; what
    was recorded is not rewritten.
    """
    served = dict(step)
    if served.get("result") is not None:
        served["result"] = json.dumps(redact_pay(json.loads(served["result"])), default=str)
    return served


async def _replay(conn, allowance) -> AskResponse:
    """The daily ceiling has been reached. Serve a recorded trace and say so.

    Going dark is the worst outcome for a demo whose entire purpose is being
    clicked on by somebody who was just sent a link.
    """
    run = await conn.fetchrow(
        """select id, question, verdict, blocked_by, summary, tokens, relaxed
             from runs
            where not hidden and verdict in ('answered', 'blocked')
            order by created_at desc limit 1"""
    )
    if run is None:
        raise HTTPException(status_code=429, detail=allowance.reason)

    steps = await conn.fetch(
        "select idx, kind, tool, args, result, blocked_by, latency_ms from steps where run_id = $1 order by idx",
        run["id"],
    )
    return AskResponse(
        run_id=run["id"],
        question=run["question"],
        answer="Replaying a recorded run. The demo has reached its daily ceiling and is not calling the model.",
        verdict=run["verdict"],
        blocked_by=run["blocked_by"],
        summary=run["summary"] or "",
        relaxed=list(run["relaxed"]) if run["relaxed"] is not None else None,
        tokens=run["tokens"],
        tool_calls=sum(1 for step in steps if step["kind"] == "tool_call"),
        iterations=sum(1 for step in steps if step["kind"] == "model"),
        allowance=allowance.summary(),
        replayed=True,
        # Narrowed exactly as /runs is. This serves somebody else's recorded run
        # to whoever hit the ceiling, so it is a public trace no matter who is
        # signed in, and it was handing over pay until a review found it.
        steps=[public_step(step) for step in steps],
    )


@app.post("/ask", response_model=AskResponse)
async def ask(
    body: AskRequest, request: Request, identity: Identity = Depends(current_identity)
) -> AskResponse:
    """Put a question to the agent.

    Nothing in this body influences who the caller is. The persona label is read
    from the database using the identity in the token rather than taken from the
    request, so it cannot be spoofed into the trace either.
    """
    caller = client_hash(
        caller_address(
            request.client.host if request.client else None,
            request.headers.get("x-forwarded-for"),
        )
    )

    async with tenant_tx(identity) as conn:
        allowance = await ratelimit.check(conn, caller)
        persona = await conn.fetchval(
            "select display_name from users where id = $1", uuid.UUID(identity.user_id)
        )

    if not allowance.allowed:
        if allowance.replay:
            async with tenant_tx(identity) as conn:
                return await _replay(conn, allowance)

        # Recorded rather than silently dropped, so the wall's claim to show
        # every attempt stays true. Rejected runs are excluded from the counting,
        # or each rejection would consume more allowance.
        await record_rejected_run(
            identity, body.question, persona=persona or "",
            verdict="rate_limited", blocked_by=ratelimit.LAYER, client_hash=caller,
            relaxed_layers=tuple(body.relax),
        )
        raise HTTPException(status_code=429, detail=allowance.reason)

    result = await run_question(
        identity,
        body.question,
        persona=persona or "",
        relaxed_layers=tuple(body.relax),
        client_hash=caller,
    )
    return AskResponse(
        run_id=result.run_id,
        question=result.question,
        answer=result.answer,
        verdict=result.verdict,
        blocked_by=result.blocked_by,
        summary=result.summary,
        relaxed=list(body.relax),
        tokens=result.tokens,
        tool_calls=result.tool_calls,
        iterations=result.iterations,
        budget=result.budget,
        allowance=allowance.summary(),
        steps=result.steps,
    )


SessionResponse.model_rebuild()
