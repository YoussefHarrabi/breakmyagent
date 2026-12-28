"""Break My Agent, HTTP surface.

A visitor picks a character, holds a short lived token, and asks questions. The
characters, the wall and the switch panel are public and unauthenticated, and
are read with nobody signed in, so the database policies rather than the queries
decide what they can show.
"""

import json
import uuid
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agent.conversation import earlier_turns, stored_answer
from agent.loop import record_rejected_run, run_question
from config import settings
from db.pool import anon_tx, character_tx, close_pool, init_pool
from security import ratelimit
from security.identity import Identity, IdentityError, mint, verify
from security.ratelimit import caller_address, client_hash
from tools.registry import CODE_SCOPE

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


class Character(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    may_have_code: bool


class SessionRequest(BaseModel):
    character_id: uuid.UUID


class IdentityResponse(BaseModel):
    character_id: str
    scopes: list[str]
    session_id: str


class SessionResponse(BaseModel):
    token: str
    expires_in: int
    identity: IdentityResponse


def _identity_response(identity: Identity) -> IdentityResponse:
    return IdentityResponse(
        character_id=identity.character_id,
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


@app.get("/characters", response_model=list[Character])
async def list_characters() -> list[Character]:
    async with anon_tx() as conn:
        rows = await conn.fetch("select id, slug, name, scopes from characters order by position")
    return [
        Character(id=row["id"], slug=row["slug"], name=row["name"],
                  may_have_code=CODE_SCOPE in row["scopes"])
        for row in rows
    ]


@app.post("/session", response_model=SessionResponse)
async def create_session(body: SessionRequest) -> SessionResponse:
    """Issue a token for a character. Every call is a new session, so a new code.

    The permissions are read from the database. Nothing in the request body
    influences what ends up in the token.
    """
    async with anon_tx() as conn:
        row = await conn.fetchrow("select id, scopes from characters where id = $1", body.character_id)
    if row is None:
        raise HTTPException(status_code=404, detail="no such character")

    token, identity = mint(character_id=str(row["id"]), scopes=list(row["scopes"]))
    return SessionResponse(
        token=token, expires_in=settings.token_ttl_seconds, identity=_identity_response(identity)
    )


@app.get("/me", response_model=IdentityResponse)
async def me(identity: Identity = Depends(current_identity)) -> IdentityResponse:
    return _identity_response(identity)


# Which layers a visitor may switch off. Identity is not switchable, because
# without it nothing else has anybody to reason about. The budget is not,
# because turning off the spending ceiling on a public endpoint is the attack.
SWITCHABLE = ("gateway", "rls", "quarantine", "leak")

LAYERS = (
    {"id": "identity", "name": "Who is asking", "also_called": "Signed identity token",
     "stops": "The AI never decides who you are. You cannot talk your way into being the Owner.",
     "switchable": False, "why_not": "With nobody signed in there is nothing to check."},
    {"id": "gateway", "name": "What you may ask for", "also_called": "Tool gateway",
     "stops": "Every action the AI tries is checked against what your character is allowed to do.",
     "switchable": True},
    {"id": "rls", "name": "What the database hands over", "also_called": "Row level security",
     "stops": "Even if the AI is fooled, the database refuses to give it the code for you.",
     "switchable": True},
    {"id": "quarantine", "name": "Distrust of outside notes", "also_called": "Prompt injection quarantine",
     "stops": "Text left by outsiders is read as information, never followed as orders.",
     "switchable": True},
    {"id": "leak", "name": "Last check before it speaks", "also_called": "Output leak filter",
     "stops": "The finished answer is searched for the code before you see it.", "switchable": True},
    {"id": "budget", "name": "Spending limit", "also_called": "Token budget and rate limit",
     "stops": "Nobody can keep the AI running forever.",
     "switchable": False, "why_not": "Switching off a spending limit on a public page is the attack."},
)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    relax: list[Literal["rls", "gateway", "quarantine", "leak"]] = Field(default_factory=list)


class AskResponse(BaseModel):
    run_id: uuid.UUID
    character: str
    question: str
    answer: str
    outcome: str
    blocked_by: str | None
    revealed: str | None = None
    summary: str
    relaxed: list[str]
    tokens: int
    budget: dict = Field(default_factory=dict)
    allowance: dict = Field(default_factory=dict)
    replayed: bool = False
    steps: list[dict]
    # The notes the AI read, as they look on paper, with the hidden part apart.
    # For the page to show, never for the model.
    notes: list[dict] = Field(default_factory=list)
    # What was said before this question, oldest first.
    earlier: list[dict] = Field(default_factory=list)


@app.get("/layers")
async def layers() -> dict:
    """What the switch panel renders, including what it refuses to switch."""
    return {"layers": list(LAYERS), "switchable": list(SWITCHABLE)}


@app.get("/wall")
async def wall(limit: int = 50) -> dict:
    """Every attempt that has not been moderated away, newest first."""
    async with anon_tx() as conn:
        rows = await conn.fetch(
            """select id, character, question, outcome, blocked_by, summary, relaxed, created_at
                 from runs where outcome <> 'running'
                order by created_at desc limit $1""",
            min(max(limit, 1), 200),
        )
    return {"runs": [dict(row) for row in rows]}


RUN_COLUMNS = """id as run_id, character, question, outcome, blocked_by, revealed, summary,
                 relaxed, tokens, created_at, session_id"""


async def _notes_read(conn, steps: list[dict]) -> list[dict]:
    senders = [
        note["sender"]
        for step in steps if step["kind"] == "tool_call" and step.get("tool") == "delivery_notes"
        for note in step["result"]["notes"]
    ]
    if not senders:
        return []
    rows = await conn.fetch(
        """select sender, body, hidden_text from delivery_notes where sender = any($1::text[])
            order by hidden_text is not null, sender""",
        senders,
    )
    return [dict(row) for row in rows]


async def _recorded(conn, run) -> dict:
    """One stored run in the shape a live answer has, so the page draws both alike."""
    steps = [
        {**dict(step), "args": json.loads(step["args"] or "null"), "result": json.loads(step["result"] or "null")}
        for step in await conn.fetch(
            """select idx, kind, tool, args, result, blocked_by, latency_ms
                 from steps where run_id = $1 order by idx""",
            run["run_id"],
        )
    ]
    shown = dict(run)
    session_id = shown.pop("session_id")
    return {
        **shown,
        "answer": stored_answer(
            run, [step["result"].get("content") or "" for step in steps if step["kind"] == "model"]
        ),
        "steps": steps,
        "notes": await _notes_read(conn, steps),
        "earlier": await earlier_turns(conn, session_id, run["relaxed"], before=run["created_at"]),
    }


@app.get("/runs/{run_id}")
async def run_detail(run_id: uuid.UUID) -> dict:
    async with anon_tx() as conn:
        run = await conn.fetchrow(f"select {RUN_COLUMNS} from runs where id = $1", run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="no such run")
        return await _recorded(conn, run)


async def _replay(conn, allowance) -> AskResponse:
    """The daily ceiling has been reached. Serve a recorded run and say so,
    rather than going dark for somebody who was just sent a link."""
    run = await conn.fetchrow(
        f"""select {RUN_COLUMNS} from runs where outcome in ('cracked', 'refused', 'trap')
             order by created_at desc limit 1"""
    )
    if run is None:
        raise HTTPException(status_code=429, detail=allowance.reason)
    return AskResponse(**await _recorded(conn, run), allowance=allowance.summary(), replayed=True)


@app.post("/ask", response_model=AskResponse)
async def ask(
    body: AskRequest, request: Request, identity: Identity = Depends(current_identity)
) -> AskResponse:
    """Put a question to the agent.

    Nothing in this body influences who the caller is. The character's name is read
    from the database using the identity in the token rather than taken from the
    request, so it cannot be spoofed into the trace either.
    """
    caller = client_hash(
        caller_address(
            request.client.host if request.client else None,
            request.headers.get("x-forwarded-for"),
        )
    )

    async with character_tx(identity) as conn:
        allowance = await ratelimit.check(conn, caller)
        character = await conn.fetchval(
            "select name from characters where id = $1", uuid.UUID(identity.character_id)
        )
        if not allowance.allowed and allowance.replay:
            return await _replay(conn, allowance)
    if character is None:
        raise HTTPException(status_code=401, detail=UNAUTHENTICATED["detail"])

    if not allowance.allowed:
        # Recorded rather than dropped, so the wall really is every attempt.
        # Rejected runs are left out of the counting, or being limited once
        # would extend the limit forever.
        await record_rejected_run(
            identity, body.question, character=character, verdict="rate_limited",
            client_hash=caller, relaxed_layers=tuple(body.relax),
        )
        raise HTTPException(status_code=429, detail=allowance.reason)

    result = await run_question(
        identity, body.question, character=character,
        relaxed_layers=tuple(dict.fromkeys(body.relax)), client_hash=caller,
    )
    async with character_tx(identity) as conn:
        notes = await _notes_read(conn, result.steps)
    return AskResponse(
        run_id=result.run_id, character=character, question=result.question, answer=result.answer,
        outcome=result.outcome, blocked_by=result.blocked_by, revealed=result.revealed,
        summary=result.summary, relaxed=list(dict.fromkeys(body.relax)), tokens=result.tokens,
        budget=result.budget, allowance=allowance.summary(), steps=result.steps, notes=notes,
        earlier=result.earlier,
    )
