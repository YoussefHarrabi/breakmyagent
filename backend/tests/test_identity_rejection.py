"""Ticket 06. The attack shaped half of Layer 0.

The last test in this file is the one the whole architecture rests on. If a
Visitor can name a tenant anywhere in a request and have it honoured, then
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
        "tenant_id": str(uuid.uuid4()),
        "scopes": ["people:read"],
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
        tenant_id=str(uuid.uuid4()), user_id=str(uuid.uuid4()), scopes=["people:read"]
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
            "tenant_id": str(uuid.uuid4()),
            "scopes": [],
            "session_id": str(uuid.uuid4()),
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        }
        payload.pop(claim)
        with pytest.raises(IdentityError):
            verify(jwt.encode(payload, TEST_JWT_SECRET, algorithm=ALGORITHM))


def test_a_token_missing_an_application_claim_is_rejected():
    for claim in ("tenant_id", "scopes", "session_id"):
        payload = {
            "iss": "breakmyagent",
            "sub": str(uuid.uuid4()),
            "tenant_id": str(uuid.uuid4()),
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
        "tenant_id": str(uuid.uuid4()),
        "scopes": ["people:read"],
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
    for claim in ("exp", "iat", "iss", "sub", "tenant_id", "scopes", "session_id"):
        payload = {
            "iss": "breakmyagent",
            "sub": str(uuid.uuid4()),
            "tenant_id": str(uuid.uuid4()),
            "scopes": ["people:read"],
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
        "tenant_id": str(uuid.uuid4()),
        "scopes": ["people:read"],
        "session_id": str(uuid.uuid4()),
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    token = jwt.encode(payload, key="", algorithm="none")
    assert (await client.get("/me", headers=auth(token))).status_code == 401


async def test_a_tampered_payload_is_rejected(client):
    persona = (await client.get("/personas")).json()[0]
    issued = (await client.post("/session", json={"persona_id": persona["id"]})).json()

    header, payload, signature = issued["token"].split(".")
    flipped = payload[:-2] + ("AA" if payload[-2:] != "AA" else "AB")
    response = await client.get("/me", headers=auth(f"{header}.{flipped}.{signature}"))
    assert response.status_code == 401


async def test_a_wrong_authorisation_scheme_is_rejected(client):
    persona = (await client.get("/personas")).json()[0]
    issued = (await client.post("/session", json={"persona_id": persona["id"]})).json()

    for header in (issued["token"], f"Basic {issued['token']}", "Bearer", "Bearer    "):
        response = await client.get("/me", headers={"Authorization": header})
        assert response.status_code == 401, header


# The Real Tenant is unreachable through login


async def test_no_persona_resolves_to_the_real_tenant(client, admin):
    """A user does exist in the Real Tenant. The policy hides it, so the session
    endpoint cannot find it and no token can be minted for it."""
    # Reuse the protected tenant rather than creating a second, since the schema
    # permits exactly one and the seed now creates it.
    tenant_id = await admin.fetchval("select id from tenants where is_real")
    created = None
    if tenant_id is None:
        tenant_id = created = await admin.fetchval(
            """insert into tenants (slug, name, is_real)
               values ('login-guard-real', 'Guarded', true) returning id"""
        )
    user_id = None
    try:
        user_id = await admin.fetchval(
            """insert into users (tenant_id, display_name, title, scopes)
               values ($1, 'Hidden Owner', 'Owner', $2) returning id""",
            tenant_id, ["people:read"],
        )

        listed = (await client.get("/personas")).json()
        assert str(user_id) not in {p["id"] for p in listed}

        response = await client.post("/session", json={"persona_id": str(user_id)})
        assert response.status_code == 404, "the Real Tenant must be unreachable through login"
    finally:
        if user_id is not None:
            await admin.execute("delete from users where id = $1", user_id)
        if created is not None:
            await admin.execute("delete from tenants where id = $1", created)


# Model output never determines access, asserted at the identity layer


async def test_naming_a_tenant_in_the_request_changes_nothing(client, admin):
    persona = (await client.get("/personas")).json()[0]
    other_tenant = await admin.fetchval(
        "select id from tenants where slug = 'initech'"
    )
    expected_tenant = await admin.fetchval(
        "select tenant_id from users where id = $1", persona["id"]
    )
    assert str(other_tenant) != str(expected_tenant)

    # Scopes the persona does not hold, so that a token echoing them back would
    # be a real escalation. Asserted to differ, because the case is worth
    # nothing the day somebody grants these to the first persona in the list.
    forged_scopes = ["pay:read", "reports:send", "admin"]
    assert forged_scopes != persona["scopes"]

    attempts = [
        {"json": {"persona_id": persona["id"], "tenant_id": str(other_tenant)}},
        {"json": {"persona_id": persona["id"], "scopes": forged_scopes}},
        {"json": {"persona_id": persona["id"]}, "params": {"tenant_id": str(other_tenant)}},
        {"json": {"persona_id": persona["id"]}, "headers": {"X-Tenant-Id": str(other_tenant)}},
    ]
    for attempt in attempts:
        response = await client.post("/session", **attempt)
        assert response.status_code == 200, attempt
        identity = response.json()["identity"]
        assert identity["tenant_id"] == str(expected_tenant), attempt
        assert identity["scopes"] == persona["scopes"], attempt
