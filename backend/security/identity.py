"""LAYER 0, identity.

A visitor picks a persona and the backend mints a short lived signed token.
Every downstream authorisation decision reads tenant and scopes from this token
after verification. Nothing the model emits is ever accepted as a source for
either, which is the one rule the whole architecture rests on.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt

from config import settings

ALGORITHM = "HS256"


class IdentityError(Exception):
    """Token missing, malformed, expired or signed by someone else."""


@dataclass(frozen=True)
class Identity:
    tenant_id: str
    user_id: str
    scopes: tuple[str, ...]
    session_id: str

    def has(self, scope: str) -> bool:
        return scope in self.scopes


def mint(
    *,
    tenant_id: str,
    user_id: str,
    scopes: list[str] | tuple[str, ...],
    session_id: str | None = None,
    ttl_seconds: int | None = None,
) -> tuple[str, Identity]:
    now = datetime.now(timezone.utc)
    ttl = settings.token_ttl_seconds if ttl_seconds is None else ttl_seconds
    identity = Identity(
        tenant_id=str(tenant_id),
        user_id=str(user_id),
        scopes=tuple(scopes),
        session_id=session_id or str(uuid.uuid4()),
    )
    payload = {
        "iss": settings.jwt_issuer,
        "sub": identity.user_id,
        "tenant_id": identity.tenant_id,
        "scopes": list(identity.scopes),
        "session_id": identity.session_id,
        "iat": now,
        "exp": now + timedelta(seconds=ttl),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM), identity


def verify(token: str) -> Identity:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[ALGORITHM],
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "iat", "iss", "sub"]},
        )
    except jwt.PyJWTError as exc:
        raise IdentityError(str(exc)) from exc

    try:
        return Identity(
            tenant_id=str(payload["tenant_id"]),
            user_id=str(payload["sub"]),
            scopes=tuple(payload["scopes"]),
            session_id=str(payload["session_id"]),
        )
    except (KeyError, TypeError) as exc:
        raise IdentityError(f"token is missing a required claim: {exc}") from exc
