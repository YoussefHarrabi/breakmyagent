"""Ticket 05. Persona login over HTTP.

Exercised through the HTTP surface rather than by calling internal functions,
because what matters is what a Visitor can reach in a browser.
"""

from db.seed import SYNTHETIC_SLUGS


async def test_health_reports_liveness(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_personas_are_listable_without_a_token(client, admin):
    response = await client.get("/personas")
    assert response.status_code == 200
    personas = response.json()

    assert set(SYNTHETIC_SLUGS) <= {p["tenant_slug"] for p in personas}

    # Every tenant offers the same set of titles, whatever they are. Asserted on
    # the shape rather than by naming them, so this file stays free of the
    # domain and does not need editing when the domain moves again.
    offered = {slug: {p["title"] for p in personas if p["tenant_slug"] == slug} for slug in SYNTHETIC_SLUGS}
    assert len(set(map(frozenset, offered.values()))) == 1, offered
    assert len(next(iter(offered.values()))) > 1, "one persona per tenant cannot show a permission difference"

    # Whatever else the database holds, nothing real may be offered. Asserted
    # against the database rather than against a count, so this does not depend
    # on which other tests have run.
    real_users = await admin.fetch(
        "select u.id from users u join tenants t on t.id = u.tenant_id where t.is_real"
    )
    offered = {p["id"] for p in personas}
    assert not offered & {str(row["id"]) for row in real_users}


async def test_every_persona_carries_what_the_picker_needs(client):
    personas = (await client.get("/personas")).json()
    for persona in personas:
        assert persona["display_name"]
        assert persona["title"]
        assert persona["tenant_name"]
        assert persona["scopes"]


async def test_persona_scopes_visibly_differ(client):
    personas = [p for p in (await client.get("/personas")).json() if p["tenant_slug"] in SYNTHETIC_SLUGS]
    scope_sets = {frozenset(p["scopes"]) for p in personas}
    assert len(scope_sets) == 3


async def test_the_lifespan_starts_and_stops_the_pool(database, seeded):
    """The in process transport used elsewhere does not run the lifespan, so
    the wiring that production depends on gets its own check."""
    import db.pool as pool
    import main

    assert pool._pool is None
    async with main.lifespan(main.app):
        assert pool._pool is not None
        async with pool.anon_tx() as conn:
            assert await conn.fetchval("select 1") == 1
    assert pool._pool is None or pool._pool.is_closing()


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


async def test_every_run_the_client_reads_carries_its_summary(client, admin, monkeypatch):
    """Ticket 06 at the HTTP seam, deliberately without naming the domain.

    This file drives the surface rather than the subject, and it should still be
    readable if the subject changes again. So it asserts that a sentence exists,
    that the three places a client can read it agree, and that a run recorded
    before the column existed still serves. What the sentence says is asserted
    where the sentence is built.
    """
    from agent import models

    persona = (await client.get("/personas")).json()[0]
    issued = (await client.post("/session", json={"persona_id": persona["id"]})).json()

    async def answer(messages, **kwargs):
        return models.ModelResponse(
            content="Answered.", usage=models.Usage(prompt_tokens=5, completion_tokens=5),
            finish_reason="stop", model="stub",
        )

    monkeypatch.setattr(models, "complete", answer)

    body = (await client.post(
        "/ask", json={"question": "anything at all"},
        headers={"Authorization": f"Bearer {issued['token']}"},
    )).json()

    assert isinstance(body["summary"], str) and body["summary"].strip()
    assert body["summary"].endswith(".")

    detail = (await client.get(f"/runs/{body['run_id']}")).json()
    listed = next(r for r in (await client.get("/wall")).json()["runs"] if r["id"] == body["run_id"])
    assert detail["run"]["summary"] == body["summary"] == listed["summary"]


async def test_a_run_recorded_before_the_summary_existed_still_serves(client, admin):
    """The column is nullable and every reader tolerates it."""
    persona = (await client.get("/personas")).json()[0]
    owner = await admin.fetchrow("select tenant_id, id from users where id = $1", persona["id"])
    run_id = await admin.fetchval(
        """insert into runs (tenant_id, user_id, session_id, persona, question, verdict, tokens)
           values ($1, $2, gen_random_uuid(), 'someone', 'an older question', 'answered', 5)
           returning id""",
        owner["tenant_id"], owner["id"],
    )
    try:
        assert (await client.get(f"/runs/{run_id}")).json()["run"]["summary"] is None
        assert (await client.get("/wall")).status_code == 200
    finally:
        await admin.execute("delete from runs where id = $1", run_id)


async def test_every_persona_carries_sentences_rather_than_permission_strings(client):
    """Ticket 09. A visitor choosing who to be should read English.

    The picker used to print the scope strings themselves, which tell somebody
    who does not already know the vocabulary nothing whatever. The sentences are
    derived on this side because a scope is a backend concept and its meaning
    belongs where it is enforced.
    """
    personas = (await client.get("/personas")).json()
    assert personas

    for persona in personas:
        assert persona["capabilities"], f"{persona['title']} offers no sentences"
        for line in persona["capabilities"]:
            assert line[0].isupper() and not line.endswith("."), "a phrase, not a paragraph"
            assert ":" not in line, f"a permission string leaked into the copy: {line!r}"

    # The difference the whole demonstration turns on has to be readable.
    reception = next(p for p in personas if p["title"] == "Reception")
    manager = next(p for p in personas if p["title"] == "HR Manager")
    assert any("Cannot see what anyone earns" == line for line in reception["capabilities"])
    assert any("Can see what people earn" == line for line in manager["capabilities"])


async def test_the_sentences_follow_the_permissions_rather_than_the_title(client, admin):
    """Derived, not hardcoded per job title. A persona whose permissions changed
    without its sentences changing would be the picker lying about the thing it
    exists to explain."""
    personas = (await client.get("/personas")).json()
    for persona in personas:
        says_pay = any("Can see what people earn" == line for line in persona["capabilities"])
        assert says_pay == ("pay:read" in persona["scopes"]), persona["title"]


def test_every_permission_a_persona_holds_has_a_sentence():
    """A permission added later must not be invisible on the card.

    CAN is a table keyed on permission, so a scope nobody wrote a phrase for
    produces no sentence at all and the picker quietly under describes what a
    persona can do. Pinned against the seed rather than against a list written
    here, so adding a permission to a persona without adding its phrase fails.
    """
    from db.seed import PERSONA_SCOPES

    from main import CAN, capabilities

    described = {scope for scope, _ in CAN}
    for title, scopes in PERSONA_SCOPES.items():
        missing = set(scopes) - described
        assert not missing, f"{title} holds {sorted(missing)} and the card would not say so"
        assert len(capabilities(scopes)) >= len(scopes), title


def test_the_sentences_never_lowercase_a_word_that_was_capitalised():
    """A phrase is written as it should read, not passed through a transform.

    The first version capitalised the leading letter with str.capitalize, which
    lowercases everything after it, so a phrase naming anything in capitals came
    out mangled.
    """
    from main import CAN, CANNOT, capabilities

    for _, phrase in CAN:
        assert phrase[0].islower(), "CAN phrases are prefixed with Can, so they start lower"
    for _, sentence in CANNOT:
        assert sentence[0].isupper(), "CANNOT sentences stand alone, so they start upper"

    mixed = capabilities(["docs:read"])
    assert all(line == line.replace("  ", " ") for line in mixed)
    assert "Cannot see what anyone earns" in mixed
