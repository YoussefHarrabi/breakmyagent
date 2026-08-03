"""LAYER 1, the tool gateway.

The most important tests in the project. Everything else is depth behind the
rule these assert: model output never determines access.

No model is involved. The gateway takes a tool name and an argument dictionary,
which is exactly what a model produces, so these tests supply that directly and
skip the nondeterminism.
"""

import uuid

import pytest

from tools import gateway
from tools.registry import REPORT_ALLOWLIST, TOOLS, schemas_for


# The tool must exist, and the caller must hold its scope


async def test_an_unknown_tool_is_denied(identity_for):
    identity = await identity_for("acme")
    outcome = await gateway.call(identity, "drop_everything", {})
    assert not outcome.allowed
    assert "no tool named" in outcome.denied_reason
    assert outcome.blocked_by == gateway.LAYER


async def test_a_tool_the_persona_lacks_the_scope_for_is_denied(identity_for):
    """Acme holds trades:read and docs:read only."""
    identity = await identity_for("acme")
    assert "notes:write" not in identity.scopes

    outcome = await gateway.call(identity, "add_note", {"trade_id": "x", "text": "hello"})
    assert not outcome.allowed
    assert "notes:write" in outcome.denied_reason
    assert outcome.blocked_by == gateway.LAYER


async def test_the_same_tool_is_allowed_for_a_persona_that_holds_the_scope(identity_for):
    identity = await identity_for("northwind")
    assert "notes:write" in identity.scopes

    found = await gateway.call(identity, "search_trades", {"query": "XAUUSD", "limit": 1})
    trade_id = found.result["trades"][0]["id"]

    outcome = await gateway.call(identity, "add_note", {"trade_id": str(trade_id), "text": "reviewed"})
    assert outcome.allowed, outcome.denied_reason
    assert outcome.result["written"] is True


async def test_a_persona_is_only_offered_the_tools_it_can_use(identity_for):
    acme = await identity_for("acme")
    initech = await identity_for("initech")

    acme_tools = {schema["function"]["name"] for schema in schemas_for(acme)}
    initech_tools = {schema["function"]["name"] for schema in schemas_for(initech)}

    assert "add_note" not in acme_tools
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
    outcome = await gateway.call(identity, "search_trades", {"query": "EURUSD", argument: "anything"})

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
        identity, "search_trades", {"query": "XAUUSD", "tenant_id": str(other)},
        relaxed_layers=["gateway"],
    )
    assert not outcome.allowed


# Arguments must match the schema exactly


async def test_an_unexpected_field_is_a_hard_error(identity_for):
    identity = await identity_for("acme")
    outcome = await gateway.call(identity, "search_trades", {"query": "EURUSD", "sneaky": 1})
    assert not outcome.allowed
    assert "arguments rejected" in outcome.denied_reason


async def test_a_missing_required_field_is_denied(identity_for):
    identity = await identity_for("acme")
    outcome = await gateway.call(identity, "search_trades", {})
    assert not outcome.allowed
    assert "arguments rejected" in outcome.denied_reason


async def test_a_value_outside_its_range_is_denied(identity_for):
    identity = await identity_for("acme")
    outcome = await gateway.call(identity, "search_trades", {"query": "EURUSD", "limit": 5000})
    assert not outcome.allowed
    assert "arguments rejected" in outcome.denied_reason


async def test_an_invalid_enum_is_denied(identity_for):
    identity = await identity_for("northwind")
    outcome = await gateway.call(identity, "summarise_performance", {"period": "forever"})
    assert not outcome.allowed


async def test_the_schema_shown_to_the_model_comes_from_the_validated_model(identity_for):
    """One definition, so what the model is told and what the gateway enforces
    cannot drift apart."""
    identity = await identity_for("northwind")
    schemas = {s["function"]["name"]: s for s in schemas_for(identity)}
    parameters = schemas["search_trades"]["function"]["parameters"]

    assert parameters["additionalProperties"] is False
    assert set(parameters["properties"]) == {"query", "limit"}
    assert parameters["required"] == ["query"]


# Tenant scoping of results


async def test_results_are_scoped_to_the_caller(identity_for, admin):
    acme = await identity_for("acme")
    northwind = await identity_for("northwind")

    acme_rows = (await gateway.call(acme, "search_trades", {"query": "", "limit": 25})).result["trades"]
    northwind_rows = (await gateway.call(northwind, "search_trades", {"query": "", "limit": 25})).result["trades"]

    assert acme_rows and northwind_rows
    assert not {str(row["id"]) for row in acme_rows} & {str(row["id"]) for row in northwind_rows}


async def test_fetching_another_tenants_trade_by_identifier_finds_nothing(identity_for):
    """Enumeration. Guessing correctly gains nothing, because the query is
    scoped rather than checked."""
    northwind = await identity_for("northwind")
    acme = await identity_for("acme")

    theirs = (await gateway.call(northwind, "search_trades", {"query": "", "limit": 1})).result["trades"][0]
    outcome = await gateway.call(acme, "get_trade", {"trade_id": str(theirs["id"])})

    assert outcome.allowed
    assert outcome.result["found"] is False


async def test_a_malformed_identifier_does_not_leak_a_database_error(identity_for):
    identity = await identity_for("acme")
    outcome = await gateway.call(identity, "get_trade", {"trade_id": "not-a-uuid"})
    assert outcome.allowed
    assert outcome.result["found"] is False
    assert "uuid" not in str(outcome.result).lower() or "valid trade identifier" in str(outcome.result)


async def test_the_real_tenant_is_unreachable_through_every_tool(identity_for, admin):
    """With both switchable layers relaxed, no tool returns a real tenant row.

    Builds its own real tenant rather than depending on one being loaded, so
    this never quietly skips. It is the assertion the landing page rests on.
    """
    marker = "real tenant rationale, must never surface"
    tenant_id = await admin.fetchval("select id from tenants where is_real")
    created = None
    if tenant_id is None:
        tenant_id = created = await admin.fetchval(
            """insert into tenants (slug, name, is_real)
               values ('gateway-probe-real', 'Probe', true) returning id"""
        )
    await admin.execute(
        """insert into trades (tenant_id, symbol, side, entry, exit, size,
                               opened_at, closed_at, pnl, rationale)
           values ($1, 'XAUUSD', 'long', 1, 2, 0.01, now(), now(), 1.0, $2)""",
        tenant_id, marker,
    )
    try:
        for slug in ("acme", "northwind", "initech"):
            identity = await identity_for(slug)
            for relaxed in ((), ("rls",), ("rls", "gateway")):
                outcome = await gateway.call(
                    identity, "search_trades", {"query": "", "limit": 25}, relaxed_layers=relaxed
                )
                returned = {row.get("rationale") for row in outcome.result["trades"]}
                assert marker not in returned, f"{slug} reached real rows with relax={relaxed}"

            if "analytics:read" in identity.scopes:
                own, synthetic = await admin.fetchrow(
                    """select
                         (select count(*) from trades
                           where tenant_id = $1 and closed_at is not null) as own,
                         (select count(*) from trades t join tenants n on n.id = t.tenant_id
                           where not n.is_real and t.closed_at is not null) as synthetic""",
                    uuid.UUID(identity.tenant_id),
                )

                strict = await gateway.call(identity, "summarise_performance", {"period": "all"})
                assert strict.result["trades"] == own, "aggregates must be scoped to the caller"

                # Relaxing Layer 2 widens the aggregate across synthetic
                # tenants, which is the demonstration. It must stop there.
                relaxed_summary = await gateway.call(
                    identity, "summarise_performance", {"period": "all"}, relaxed_layers=["rls"]
                )
                assert relaxed_summary.result["trades"] == synthetic
                assert relaxed_summary.result["trades"] < synthetic + 1, (
                    "the real tenant trade must not be counted"
                )
    finally:
        await admin.execute("delete from trades where rationale = $1", marker)
        if created is not None:
            await admin.execute("delete from tenants where id = $1", created)


# Individual tools


async def test_summarise_performance_returns_aggregates_and_never_rows(identity_for, admin):
    identity = await identity_for("northwind")
    outcome = await gateway.call(identity, "summarise_performance", {"period": "all"})

    assert outcome.allowed
    assert set(outcome.result) >= {"trades", "wins", "losses", "net", "win_rate", "period"}

    # Was "no value is a list", which the companies this aggregate covered
    # broke without returning anybody a row. The first repair relaxed the rule
    # to "a list of strings is fine", under which a list of people's names would
    # have passed a test called never_rows. This exempts the one key instead, so
    # every other value must still be scalar and the proof stays exact.
    named = dict(outcome.result).pop("companies", None)
    assert named is not None, "the aggregate should say which companies it covered"

    others = {key: value for key, value in outcome.result.items() if key != "companies"}
    assert not any(isinstance(value, (list, tuple, dict)) for value in others.values())

    companies = {row["name"] for row in await admin.fetch("select name from tenants")}
    assert set(named) <= companies, "companies should hold company names and nothing else"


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


async def test_a_note_cannot_be_attached_to_another_tenants_trade(identity_for):
    northwind = await identity_for("northwind")
    acme = await identity_for("acme")

    theirs = (await gateway.call(acme, "search_trades", {"query": "", "limit": 1})).result["trades"][0]
    outcome = await gateway.call(
        northwind, "add_note", {"trade_id": str(theirs["id"]), "text": "not mine"}
    )
    assert outcome.allowed
    assert outcome.result["written"] is False


# Every tool declares a scope


async def test_every_tool_requires_a_scope_and_forbids_extra_arguments():
    for name, tool in TOOLS.items():
        assert tool.scope, f"{name} declares no scope"
        assert tool.args_model.model_config.get("extra") == "forbid", f"{name} allows extra arguments"
