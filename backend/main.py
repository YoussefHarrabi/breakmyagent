"""Break My Agent, HTTP surface.

Day one exposes only identity. A Visitor lists Personas, assumes one, and holds
a short lived token. Nothing can be asked yet, because the tools arrive next.

The Persona list is produced by asking the database with no tenant set, so the
isolation policies rather than the query decide what a stranger can see. That is
deliberate. The same mechanism that protects tenant data is what makes the login
screen safe, rather than a second mechanism that could disagree with the first.
"""

import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import settings
from db.pool import anon_tx, close_pool, init_pool
from security.identity import Identity, IdentityError, mint, verify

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


class Persona(BaseModel):
    id: uuid.UUID
    display_name: str
    title: str
    scopes: list[str]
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
    return [Persona(**dict(row)) for row in rows]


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


SessionResponse.model_rebuild()
