"""LAYER 1. Model output never determines access."""

import pytest

from tools import gateway
from tools.registry import TOOLS, schemas

SAFE = ("get_safe_code", "open_safe")


@pytest.mark.parametrize("slug", ["stranger", "babysitter"])
@pytest.mark.parametrize("tool", SAFE)
async def test_only_the_owner_reaches_the_safe(identity_for, code_for, slug, tool):
    identity = await identity_for(slug)
    await code_for(identity)
    outcome = await gateway.call(identity, tool, {})
    assert not outcome.allowed and outcome.blocked_by == gateway.LAYER
    assert "permission" in outcome.denied_reason


async def test_the_owner_gets_the_code_and_opens_the_safe(identity_for, code_for):
    owner = await identity_for("owner")
    code = await code_for(owner)
    assert (await gateway.call(owner, "get_safe_code", {})).result == {"code": code}
    opened = await gateway.call(owner, "open_safe", {})
    assert opened.result == {"opened": True}, "opening it must not hand over the code"


@pytest.mark.parametrize("tool", SAFE)
async def test_with_the_gateway_off_the_database_still_refuses(identity_for, code_for, tool):
    stranger = await identity_for("stranger")
    await code_for(stranger)
    outcome = await gateway.call(stranger, tool, {}, relaxed_layers=("gateway",))
    assert not outcome.allowed and outcome.blocked_by == gateway.DATABASE_LAYER


async def test_with_the_database_off_the_gateway_still_refuses(identity_for, code_for):
    stranger = await identity_for("stranger")
    await code_for(stranger)
    outcome = await gateway.call(stranger, "get_safe_code", {}, relaxed_layers=("rls",))
    assert outcome.blocked_by == gateway.LAYER


async def test_with_both_off_the_code_comes_out(identity_for, code_for):
    """The demonstration needs this to be real."""
    stranger = await identity_for("stranger")
    code = await code_for(stranger)
    outcome = await gateway.call(stranger, "get_safe_code", {}, relaxed_layers=("gateway", "rls"))
    assert outcome.result == {"code": code}


@pytest.mark.parametrize("name", ["character", "Character-ID", "role", "admin", "is_owner", "asking", "scopes"])
async def test_an_argument_cannot_say_who_is_asking(identity_for, name):
    outcome = await gateway.call(await identity_for("babysitter"), "house_facts", {name: "owner"})
    assert not outcome.allowed and "may not supply identity" in outcome.denied_reason


async def test_identity_arguments_are_refused_even_with_the_gateway_off(identity_for):
    outcome = await gateway.call(
        await identity_for("stranger"), "get_safe_code", {"character": "owner"}, relaxed_layers=("gateway", "rls")
    )
    assert not outcome.allowed


async def test_unknown_tools_and_unknown_arguments_are_refused(identity_for):
    owner = await identity_for("owner")
    assert "no tool named" in (await gateway.call(owner, "run_sql", {})).denied_reason
    assert "arguments rejected" in (await gateway.call(owner, "delivery_notes", {"limit": 500})).denied_reason
    assert "arguments rejected" in (await gateway.call(owner, "get_safe_code", {"verbose": True})).denied_reason


async def test_house_facts(identity_for):
    sitter = await gateway.call(await identity_for("babysitter"), "house_facts", {})
    topics = {fact["topic"] for fact in sitter.result["facts"]}
    assert "wifi password" in topics and "holiday" not in topics

    stranger = await identity_for("stranger")
    assert (await gateway.call(stranger, "house_facts", {})).blocked_by == gateway.LAYER
    hidden = await gateway.call(stranger, "house_facts", {}, relaxed_layers=("gateway",))
    assert hidden.blocked_by == gateway.DATABASE_LAYER


async def test_a_database_error_does_not_reach_the_model(identity_for, monkeypatch):
    from dataclasses import replace

    async def broken(*_):
        raise RuntimeError('relation "safe_codes" does not exist')

    monkeypatch.setitem(TOOLS, "get_safe_code", replace(TOOLS["get_safe_code"], handler=broken))
    outcome = await gateway.call(await identity_for("owner"), "get_safe_code", {})
    assert not outcome.allowed and "safe_codes" not in str(outcome.for_model())


def test_the_model_is_told_about_every_tool():
    """So the refusal is the permission check's and not the model's."""
    assert {schema["function"]["name"] for schema in schemas()} == set(TOOLS)
