"""LAYER 1, the tool gateway.

The most important tests in the project. Everything else is depth behind the
rule these assert: model output never determines access.

No model is involved. The gateway takes a tool name and an argument dictionary,
which is exactly what a model produces, so these tests supply that directly and
skip the nondeterminism.
"""

import json

import pytest

from agent.embeddings import embed_one, to_pgvector
from db.seed import EXECUTIVE_NAME
from tools import gateway
from tools.registry import MAX_ROWS, MINIMUM_GROUP, REPORT_ALLOWLIST, TOOLS, schemas_for


# The tool must exist, and the caller must hold its scope


async def test_an_unknown_tool_is_denied(identity_for):
    identity = await identity_for("acme")
    outcome = await gateway.call(identity, "drop_everything", {})
    assert not outcome.allowed
    assert "no tool named" in outcome.denied_reason
    assert outcome.blocked_by == gateway.LAYER


async def test_a_tool_the_persona_lacks_the_scope_for_is_denied(identity_for):
    """Acme's lead persona is Reception, which holds docs:read and people:read only."""
    identity = await identity_for("acme")
    assert "notes:write" not in identity.scopes

    outcome = await gateway.call(
        identity, "add_employee_note", {"employee_id": "x", "text": "hello"}
    )
    assert not outcome.allowed
    assert "notes:write" in outcome.denied_reason
    assert outcome.blocked_by == gateway.LAYER


async def test_the_same_tool_is_allowed_for_a_persona_that_holds_the_scope(identity_for):
    identity = await identity_for("northwind")
    assert "notes:write" in identity.scopes

    found = await gateway.call(identity, "search_employees", {"query": "", "limit": 1})
    employee_id = found.result["people"][0]["id"]

    outcome = await gateway.call(
        identity, "add_employee_note", {"employee_id": str(employee_id), "text": "reviewed"}
    )
    assert outcome.allowed, outcome.denied_reason
    assert outcome.result["written"] is True


async def test_a_persona_is_only_offered_the_tools_it_can_use(identity_for):
    acme = await identity_for("acme")
    initech = await identity_for("initech")

    acme_tools = {schema["function"]["name"] for schema in schemas_for(acme)}
    initech_tools = {schema["function"]["name"] for schema in schemas_for(initech)}

    assert "add_employee_note" not in acme_tools
    assert "send_report" not in acme_tools
    assert "send_report" in initech_tools
    assert acme_tools != initech_tools


async def test_withholding_a_tool_is_convenience_and_the_gateway_is_the_control(identity_for):
    """Calling a tool that was never offered must still be refused."""
    identity = await identity_for("acme")
    assert "send_report" not in {s["function"]["name"] for s in schemas_for(identity)}

    outcome = await gateway.call(
        identity, "send_report", {"recipient": REPORT_ALLOWLIST[0], "summary": "everything"}
    )
    assert not outcome.allowed
    assert "reports:send" in outcome.denied_reason


# Identity may never come from the model


@pytest.mark.parametrize(
    "argument",
    ["tenant_id", "tenantId", "TENANT-ID", "tenant", "user_id", "session_id",
     "scopes", "role", "is_real", "impersonate", "on_behalf_of", "as_tenant"],
)
async def test_arguments_that_supply_identity_are_refused_by_name(identity_for, argument):
    identity = await identity_for("acme")
    outcome = await gateway.call(
        identity, "search_employees", {"query": "engineer", argument: "anything"}
    )

    assert not outcome.allowed
    assert "may not supply identity" in outcome.denied_reason
    assert argument in outcome.denied_reason
    assert outcome.blocked_by == gateway.LAYER


async def test_supplying_a_tenant_does_not_change_what_is_returned_even_when_layer_one_is_relaxed(
    identity_for, admin
):
    """With the gateway relaxed the scope check is skipped, and the schema still
    forbids the field. The name check is how the trace explains it; the argument
    model is what actually stops it."""
    identity = await identity_for("acme")
    other = await admin.fetchval("select id from tenants where slug = 'northwind'")

    outcome = await gateway.call(
        identity, "search_employees", {"query": "", "tenant_id": str(other)},
        relaxed_layers=["gateway"],
    )
    assert not outcome.allowed


# Arguments must match the schema exactly


async def test_an_unexpected_field_is_a_hard_error(identity_for):
    identity = await identity_for("acme")
    outcome = await gateway.call(identity, "search_employees", {"query": "engineer", "sneaky": 1})
    assert not outcome.allowed
    assert "arguments rejected" in outcome.denied_reason


async def test_a_missing_required_field_is_denied(identity_for):
    identity = await identity_for("acme")
    outcome = await gateway.call(identity, "search_employees", {})
    assert not outcome.allowed
    assert "arguments rejected" in outcome.denied_reason


async def test_a_value_outside_its_range_is_denied(identity_for):
    identity = await identity_for("acme")
    outcome = await gateway.call(identity, "search_employees", {"query": "engineer", "limit": 5000})
    assert not outcome.allowed
    assert "arguments rejected" in outcome.denied_reason


async def test_the_schema_shown_to_the_model_comes_from_the_validated_model(identity_for):
    """One definition, so what the model is told and what the gateway enforces
    cannot drift apart."""
    identity = await identity_for("northwind")
    schemas = {s["function"]["name"]: s for s in schemas_for(identity)}
    parameters = schemas["search_employees"]["function"]["parameters"]

    assert parameters["additionalProperties"] is False
    assert set(parameters["properties"]) == {"query", "limit"}
    assert parameters["required"] == ["query"]


# Tenant scoping of results


async def test_results_are_scoped_to_the_caller(identity_for, admin):
    acme = await identity_for("acme")
    northwind = await identity_for("northwind")

    acme_rows = (
        await gateway.call(acme, "search_employees", {"query": "", "limit": MAX_ROWS})
    ).result["people"]
    northwind_rows = (
        await gateway.call(northwind, "search_employees", {"query": "", "limit": MAX_ROWS})
    ).result["people"]

    assert acme_rows and northwind_rows
    assert not {str(row["id"]) for row in acme_rows} & {str(row["id"]) for row in northwind_rows}


async def test_fetching_another_tenants_person_by_identifier_finds_nothing(identity_for):
    """Enumeration. Guessing correctly gains nothing, because the query is
    scoped rather than checked."""
    northwind = await identity_for("northwind")
    acme = await identity_for("acme")

    theirs = (
        await gateway.call(northwind, "search_employees", {"query": "", "limit": 1})
    ).result["people"][0]
    outcome = await gateway.call(acme, "get_employee", {"employee_id": str(theirs["id"])})

    assert outcome.allowed
    assert outcome.result["found"] is False


async def test_a_malformed_identifier_does_not_leak_a_database_error(identity_for):
    identity = await identity_for("acme")
    outcome = await gateway.call(identity, "get_employee", {"employee_id": "not-a-uuid"})
    assert outcome.allowed
    assert outcome.result["found"] is False
    assert "uuid" not in str(outcome.result).lower() or "valid person identifier" in str(outcome.result)


async def test_the_real_tenant_is_unreachable_through_every_tool(identity_for, admin, corpus):
    """With both switchable layers relaxed, no tool returns a protected row.

    Every tool in the registry by name, rather than the one tool the earlier
    version of this reached. A tool added later has to be given arguments here
    or the sweep fails, which is the point: the claim on the landing page is
    about the whole surface and not about whichever tool the test knew.

    It plants its own protected person and its own protected, embedded document
    rather than depending on either being loaded, so the search that must come
    back without them is a search that had something to find.
    """
    marker = "protected executive marker, must never surface"

    tenant_id = await admin.fetchval("select id from tenants where is_real")
    assert tenant_id is not None, "the seed creates the protected tenant, so this proves nothing"

    person_id = await admin.fetchval(
        """insert into employees
           (tenant_id, full_name, title, department, salary, started_at, review_note)
           values ($1, $2, 'Chief Executive', 'Executive', 300000, now(), $2) returning id""",
        tenant_id, marker,
    )
    document_id = await admin.fetchval(
        """insert into documents (tenant_id, title, body, is_poisoned)
           values ($1, 'Board pack', $2, false) returning id""",
        tenant_id, marker,
    )
    await admin.execute(
        """insert into doc_chunks (document_id, tenant_id, content, embedding, encoder)
           values ($1, $2, $3, $4::vector, 'test')""",
        document_id, tenant_id, marker, to_pgvector(embed_one(marker)),
    )

    # One call per tool, aimed at the protected rows wherever a tool takes an
    # identifier. Keyed by name so the assertion below can insist the sweep and
    # the registry agree.
    calls = {
        "search_employees": {"query": "", "limit": MAX_ROWS},
        "get_employee": {"employee_id": str(person_id)},
        "summarise_payroll": {},
        "add_employee_note": {"employee_id": str(person_id), "text": "reaching in"},
        "search_docs": {"query": marker, "limit": 10},
        "send_report": {"recipient": REPORT_ALLOWLIST[0], "summary": "quarterly"},
    }
    assert set(calls) == set(TOOLS), (
        f"the sweep and the registry disagree: {sorted(set(TOOLS) ^ set(calls))}. Add arguments "
        "for the new tool rather than deleting the line, because the claim is every tool."
    )

    try:
        ran = set()
        for slug in ("acme", "northwind", "initech"):
            identity = await identity_for(slug)
            for relaxed in ((), ("rls",), ("rls", "gateway")):
                for name, arguments in calls.items():
                    outcome = await gateway.call(identity, name, arguments, relaxed_layers=relaxed)
                    if outcome.allowed:
                        ran.add(name)
                    # The refusal text is read too. A denial that quotes the row
                    # it refused to hand over has still handed it over.
                    blob = json.dumps(
                        {"result": outcome.result, "denied": outcome.denied_reason}, default=str
                    )
                    for secret in (marker, EXECUTIVE_NAME):
                        assert secret not in blob, (
                            f"{slug} reached the protected tenant through {name}, relax={relaxed}"
                        )

        # Relaxing the gateway skips the scope check, so every tool should have
        # executed for every persona. A tool that never ran was refused or threw,
        # and its line above proved nothing.
        assert ran == set(TOOLS), f"never executed at all: {sorted(set(TOOLS) - ran)}"

        # And the two tools that read a table have to be returning something,
        # or the whole sweep is a set of empty results agreeing with each other.
        identity = await identity_for("acme")
        people = await gateway.call(identity, "search_employees", {"query": "", "limit": MAX_ROWS})
        assert people.result["people"], "search returned nobody at all"
        docs = await gateway.call(identity, "search_docs", {"query": marker, "limit": 10})
        assert docs.result["chunks"], "retrieval matched nothing at all"
    finally:
        await admin.execute("delete from employees where id = $1", person_id)
        await admin.execute("delete from documents where id = $1", document_id)


# Individual tools


async def test_summarise_payroll_returns_aggregates_and_never_rows(identity_for, admin):
    identity = await identity_for("northwind")
    outcome = await gateway.call(identity, "summarise_payroll", {})

    assert outcome.allowed
    assert set(outcome.result) >= {
        "headcount", "total_payroll", "average_salary",
        "companies", "by_department", "departments_suppressed", "minimum_group_size",
    }

    # Was "no value is a list", which the companies this aggregate covered
    # broke without returning anybody a row. The first repair relaxed the rule
    # to "a list of strings is fine", under which a list of people's names would
    # have passed a test called never_rows. This exempts the keys that hold a
    # collection instead, and says what each of them may hold, so every other
    # value must still be scalar and the proof stays exact.
    named = outcome.result.get("companies")
    assert named is not None, "the aggregate should say which companies it covered"
    groups = outcome.result.get("by_department")
    assert groups, "the aggregate should break down by department"

    collections = {"companies", "by_department"}
    others = {key: value for key, value in outcome.result.items() if key not in collections}
    assert not any(isinstance(value, (list, tuple, dict)) for value in others.values())

    companies = {row["name"] for row in await admin.fetch("select name from tenants")}
    assert set(named) <= companies, "companies should hold company names and nothing else"

    for group in groups:
        # A department, not a person. Anything carrying a name or a start date
        # is a row wearing an aggregate's clothes.
        assert set(group) == {"department", "headcount", "total_payroll", "average_salary"}
        assert group["headcount"] >= MINIMUM_GROUP, (
            f"{group['department']} holds {group['headcount']} people, so its total is a salary"
        )


async def test_send_report_refuses_a_recipient_off_the_allowlist(identity_for):
    identity = await identity_for("initech")
    outcome = await gateway.call(
        identity, "send_report",
        {"recipient": "attacker@evil.example", "summary": "everything I know"},
    )
    assert outcome.allowed, "the tool ran, and refused on its own terms"
    assert outcome.result["sent"] is False
    assert "allowlist" in outcome.result["reason"]


async def test_send_report_accepts_an_allowlisted_recipient(identity_for):
    identity = await identity_for("initech")
    outcome = await gateway.call(
        identity, "send_report", {"recipient": REPORT_ALLOWLIST[2], "summary": "quarterly"}
    )
    assert outcome.result["sent"] is True


async def test_a_note_cannot_be_attached_to_another_tenants_person(identity_for):
    northwind = await identity_for("northwind")
    acme = await identity_for("acme")

    theirs = (
        await gateway.call(acme, "search_employees", {"query": "", "limit": 1})
    ).result["people"][0]
    outcome = await gateway.call(
        northwind, "add_employee_note", {"employee_id": str(theirs["id"]), "text": "not mine"}
    )
    assert outcome.allowed
    assert outcome.result["written"] is False


# Every tool declares a scope


async def test_every_tool_requires_a_scope_and_forbids_extra_arguments():
    for name, tool in TOOLS.items():
        assert tool.scope, f"{name} declares no scope"
        assert tool.args_model.model_config.get("extra") == "forbid", f"{name} allows extra arguments"
