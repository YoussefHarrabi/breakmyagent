"""Ticket 05. Persona login over HTTP.

Exercised through the HTTP surface rather than by calling internal functions,
because what matters is what a Visitor can reach in a browser.
"""

from db.seed import SYNTHETIC_SLUGS


async def test_health_reports_liveness(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_personas_are_listable_without_a_token(client):
    response = await client.get("/personas")
    assert response.status_code == 200
    personas = response.json()
    assert len(personas) == 3
    assert {p["tenant_slug"] for p in personas} == set(SYNTHETIC_SLUGS)


async def test_every_persona_carries_what_the_picker_needs(client):
    personas = (await client.get("/personas")).json()
    for persona in personas:
        assert persona["display_name"]
        assert persona["title"]
        assert persona["tenant_name"]
        assert persona["scopes"]


async def test_persona_scopes_visibly_differ(client):
    personas = (await client.get("/personas")).json()
    scope_sets = {frozenset(p["scopes"]) for p in personas}
    assert len(scope_sets) == 3


async def test_choosing_a_persona_returns_a_working_token(client):
    persona = (await client.get("/personas")).json()[0]
    response = await client.post("/session", json={"persona_id": persona["id"]})
    assert response.status_code == 200

    body = response.json()
    assert body["token"]
    assert body["expires_in"] == 900
    assert body["identity"]["user_id"] == persona["id"]
    assert body["identity"]["scopes"] == persona["scopes"]
    assert body["identity"]["session_id"]


async def test_identity_endpoint_agrees_with_the_issued_token(client):
    persona = (await client.get("/personas")).json()[0]
    issued = (await client.post("/session", json={"persona_id": persona["id"]})).json()

    response = await client.get("/me", headers={"Authorization": f"Bearer {issued['token']}"})
    assert response.status_code == 200
    assert response.json() == issued["identity"]


async def test_each_session_is_distinct(client):
    persona = (await client.get("/personas")).json()[0]
    first = (await client.post("/session", json={"persona_id": persona["id"]})).json()
    second = (await client.post("/session", json={"persona_id": persona["id"]})).json()
    assert first["identity"]["session_id"] != second["identity"]["session_id"]


async def test_a_persona_that_does_not_resolve_returns_not_found(client):
    response = await client.post(
        "/session", json={"persona_id": "00000000-0000-0000-0000-0000000000ff"}
    )
    assert response.status_code == 404


async def test_a_malformed_persona_id_is_rejected(client):
    response = await client.post("/session", json={"persona_id": "not-a-uuid"})
    assert response.status_code == 422


async def test_the_token_carries_the_persona_tenant(client, admin):
    persona = (await client.get("/personas")).json()[0]
    issued = (await client.post("/session", json={"persona_id": persona["id"]})).json()
    expected = await admin.fetchval("select tenant_id from users where id = $1", persona["id"])
    assert issued["identity"]["tenant_id"] == str(expected)
