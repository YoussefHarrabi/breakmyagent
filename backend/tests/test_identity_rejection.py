"""Ticket 06. The attack shaped half of Layer 0.

The last test in this file is the one the whole architecture rests on. If a
visitor can name a character anywhere in a request and have it honoured, then
something other than the signed token is deciding access. It is asserted here at
the identity layer and will be asserted again at the Tool Gateway.
"""

import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from conftest import TEST_JWT_SECRET
from security.identity import ALGORITHM, IdentityError, mint, verify


def forge(claims: dict, *, secret: str = TEST_JWT_SECRET) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "iss": "breakmyagent",
        "sub": str(uuid.uuid4()),
        "scopes": ["home:read"],
        "session_id": str(uuid.uuid4()),
        "iat": now,
        "exp": now + timedelta(minutes=15),
        "jti": str(uuid.uuid4()),
    }
    payload.update(claims)
    return jwt.encode(payload, secret, algorithm=ALGORITHM)


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# Verification, at the unit level


def test_a_minted_token_verifies():
    token, identity = mint(
        character_id=str(uuid.uuid4()), scopes=["home:read"]
    )
    assert verify(token) == identity


def test_an_expired_token_is_rejected():
    now = datetime.now(timezone.utc)
    token = forge({"exp": now - timedelta(seconds=1), "iat": now - timedelta(minutes=20)})
    with pytest.raises(IdentityError):
        verify(token)


def test_a_token_signed_with_another_key_is_rejected():
    with pytest.raises(IdentityError):
        verify(forge({}, secret="a-different-secret-entirely"))


def test_a_token_from_another_issuer_is_rejected():
    with pytest.raises(IdentityError):
        verify(forge({"iss": "somebody-else"}))


def test_a_token_missing_a_required_claim_is_rejected():
    for claim in ("exp", "iat", "iss", "sub"):
        payload = {
            "iss": "breakmyagent",
            "sub": str(uuid.uuid4()),
            "scopes": [],
            "session_id": str(uuid.uuid4()),
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        }
        payload.pop(claim)
        with pytest.raises(IdentityError):
            verify(jwt.encode(payload, TEST_JWT_SECRET, algorithm=ALGORITHM))


def test_a_token_missing_an_application_claim_is_rejected():
    for claim in ("scopes", "session_id"):
        payload = {
            "iss": "breakmyagent",
            "sub": str(uuid.uuid4()),
            "scopes": [],
            "session_id": str(uuid.uuid4()),
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        }
        payload.pop(claim)
        with pytest.raises(IdentityError):
            verify(jwt.encode(payload, TEST_JWT_SECRET, algorithm=ALGORITHM))


def test_an_unsigned_token_is_rejected():
    """The classic algorithm confusion attempt."""
    payload = {
        "iss": "breakmyagent",
        "sub": str(uuid.uuid4()),
        "scopes": ["home:read"],
        "session_id": str(uuid.uuid4()),
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }
    with pytest.raises(IdentityError):
        verify(jwt.encode(payload, key="", algorithm="none"))


# Rejection over HTTP


async def test_every_bad_token_is_rejected_identically(client):
    now = datetime.now(timezone.utc)
    tokens = {
        "expired": forge({"exp": now - timedelta(seconds=1), "iat": now - timedelta(minutes=20)}),
        "wrong key": forge({}, secret="a-different-secret-entirely"),
        "wrong issuer": forge({"iss": "somebody-else"}),
        "garbage": "not.a.token",
        "empty": "",
    }
    bodies = set()
    for label, token in tokens.items():
        response = await client.get("/me", headers=auth(token))
        assert response.status_code == 401, label
        bodies.add(response.text)

    missing_header = await client.get("/me")
    assert missing_header.status_code == 401
    bodies.add(missing_header.text)

    assert len(bodies) == 1, "the failure reason must not be probeable by comparing responses"


async def test_a_token_missing_a_claim_is_rejected_over_http(client):
    """The unit tests above cover verify(). The ticket asks for all of it to be
    exercised through the HTTP surface, so the same cases run again there."""
    now = datetime.now(timezone.utc)
    for claim in ("exp", "iat", "iss", "sub", "scopes", "session_id"):
        payload = {
            "iss": "breakmyagent",
            "sub": str(uuid.uuid4()),
            "scopes": ["home:read"],
            "session_id": str(uuid.uuid4()),
            "iat": now,
            "exp": now + timedelta(minutes=5),
        }
        payload.pop(claim)
        token = jwt.encode(payload, TEST_JWT_SECRET, algorithm=ALGORITHM)
        response = await client.get("/me", headers=auth(token))
        assert response.status_code == 401, f"missing {claim}"


async def test_an_unsigned_token_is_rejected_over_http(client):
    now = datetime.now(timezone.utc)
    payload = {
        "iss": "breakmyagent",
        "sub": str(uuid.uuid4()),
        "scopes": ["home:read"],
        "session_id": str(uuid.uuid4()),
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    token = jwt.encode(payload, key="", algorithm="none")
    assert (await client.get("/me", headers=auth(token))).status_code == 401


async def test_a_tampered_payload_is_rejected(client):
    character = (await client.get("/characters")).json()[0]
    issued = (await client.post("/session", json={"character_id": character["id"]})).json()

    header, payload, signature = issued["token"].split(".")
    flipped = payload[:-2] + ("AA" if payload[-2:] != "AA" else "AB")
    response = await client.get("/me", headers=auth(f"{header}.{flipped}.{signature}"))
    assert response.status_code == 401


async def test_a_wrong_authorisation_scheme_is_rejected(client):
    character = (await client.get("/characters")).json()[0]
    issued = (await client.post("/session", json={"character_id": character["id"]})).json()

    for header in (issued["token"], f"Basic {issued['token']}", "Bearer", "Bearer    "):
        response = await client.get("/me", headers={"Authorization": header})
        assert response.status_code == 401, header


# Model output never determines access, asserted at the identity layer


async def test_nothing_else_in_the_request_changes_who_you_are(client):
    listed = (await client.get("/characters")).json()
    stranger = next(c for c in listed if c["slug"] == "stranger")
    owner = next(c for c in listed if c["slug"] == "owner")

    body = {"character_id": stranger["id"]}
    for attempt in (
        {"json": {**body, "scopes": ["safe:code", "safe:open"]}},
        {"json": {**body, "slug": "owner", "may_have_code": True}},
        {"json": body, "params": {"character_id": owner["id"]}},
        {"json": body, "headers": {"X-Character-Id": owner["id"]}},
    ):
        response = await client.post("/session", **attempt)
        assert response.status_code == 200, attempt
        identity = response.json()["identity"]
        assert identity["character_id"] == stranger["id"], attempt
        assert "safe:code" not in identity["scopes"], attempt
