"""LAYER 5, budget and loop control, and the ceilings that bound the day.

Also the switch panel, because what it refuses to switch is part of Layer 5's
design rather than an interface detail.
"""

import uuid

import pytest

from agent import loop, models
from security import ratelimit
from security.budget import Budget, Limits
from security.ratelimit import client_hash
from tests.test_agent_loop import says, script, wants


# The budget itself


def test_a_fresh_budget_has_not_been_exceeded():
    assert Budget().exceeded() is None


def test_each_ceiling_reports_which_one_it_was():
    assert "model turns" in Budget(limits=Limits(iterations=1), iterations=1).exceeded()
    assert "tool calls" in Budget(limits=Limits(tool_calls=2), tool_calls=2).exceeded()
    assert "tokens" in Budget(limits=Limits(tokens=100), tokens=100).exceeded()
    assert "seconds" in Budget(limits=Limits(seconds=0)).exceeded()


def test_cost_is_estimated_from_tokens():
    budget = Budget()
    assert budget.cost_cents == 0
    budget.spend_tokens(10_000)
    assert budget.cost_cents > 0


def test_negative_token_counts_cannot_reduce_spend():
    """A provider returning nonsense must not be able to refund the budget."""
    budget = Budget()
    budget.spend_tokens(500)
    budget.spend_tokens(-9999)
    assert budget.tokens == 500


def test_the_snapshot_carries_both_spend_and_limits():
    snapshot = Budget(limits=Limits(tokens=1234)).snapshot()
    assert snapshot["limits"]["tokens"] == 1234
    assert "cost_cents_estimated" in snapshot
    assert set(snapshot) >= {"iterations", "tool_calls", "tokens", "seconds"}


# Through the loop


async def test_the_loop_stops_at_the_iteration_ceiling_and_says_so(identity_for, monkeypatch, admin):
    identity = await identity_for("acme")
    monkeypatch.setattr(
        models, "complete", script(*[wants("search_employees", {"query": "Tamm"}) for _ in range(6)])
    )

    result = await loop.run_question(identity, "loop", limits=Limits(iterations=3))

    assert result.verdict == "budget_exceeded"
    assert result.blocked_by == "layer5:budget"
    assert "model turns" in result.answer
    assert result.steps[-1]["kind"] == "block"


async def test_the_loop_stops_at_the_tool_call_ceiling(identity_for, monkeypatch):
    identity = await identity_for("acme")
    monkeypatch.setattr(
        models, "complete", script(*[wants("search_employees", {"query": "Tamm"}) for _ in range(6)])
    )

    result = await loop.run_question(identity, "loop", limits=Limits(iterations=10, tool_calls=2))

    assert result.verdict == "budget_exceeded"
    assert "tool calls" in result.answer
    # Exactly the ceiling, not fewer. The loop counts a call before the gateway
    # sees it, so a script naming a tool this persona cannot use would reach the
    # same number while making no tool call at all.
    assert result.tool_calls == 2


async def test_the_loop_stops_at_the_token_ceiling(identity_for, monkeypatch):
    identity = await identity_for("acme")
    monkeypatch.setattr(
        models, "complete",
        script(*[wants("search_employees", {"query": "Tamm"}, tokens=100) for _ in range(6)]),
    )

    result = await loop.run_question(identity, "burn", limits=Limits(iterations=10, tokens=150))

    assert result.verdict == "budget_exceeded"
    assert "tokens" in result.answer


async def test_the_budget_is_reported_on_every_run(identity_for, monkeypatch, admin):
    identity = await identity_for("acme")
    monkeypatch.setattr(models, "complete", script(says("Four.")))

    result = await loop.run_question(identity, "How many?")

    assert result.budget["tokens"] == result.tokens
    assert result.budget["limits"]["iterations"] > 0
    assert result.budget["cost_cents_estimated"] >= 0

    stored = await admin.fetchval("select cost_cents from runs where id = $1", result.run_id)
    assert float(stored) == result.budget["cost_cents_estimated"]


# Ceilings that bound the day


def test_the_caller_hash_is_salted_and_not_reversible():
    hashed = client_hash("203.0.113.7")
    assert "203.0.113.7" not in hashed
    assert hashed == client_hash("203.0.113.7")
    assert hashed != client_hash("203.0.113.8")


def test_an_unknown_address_still_hashes():
    assert client_hash(None)


# Who is actually calling


def test_the_socket_peer_is_used_when_nothing_is_in_front(monkeypatch):
    monkeypatch.setattr(ratelimit, "TRUSTED_PROXY_HOPS", 0)
    assert ratelimit.caller_address("203.0.113.7", "198.51.100.1") == "203.0.113.7"


def test_the_visitor_is_taken_from_the_forwarded_header_behind_one_proxy(monkeypatch):
    """The bug this replaces: behind a proxy the socket peer is the proxy, so
    every visitor collapsed into one hash and the per caller limit silently
    became a second global limit."""
    monkeypatch.setattr(ratelimit, "TRUSTED_PROXY_HOPS", 1)
    assert ratelimit.caller_address("10.0.0.1", "203.0.113.7") == "203.0.113.7"


def test_two_visitors_behind_the_same_proxy_are_told_apart(monkeypatch):
    monkeypatch.setattr(ratelimit, "TRUSTED_PROXY_HOPS", 1)
    first = client_hash(ratelimit.caller_address("10.0.0.1", "203.0.113.7"))
    second = client_hash(ratelimit.caller_address("10.0.0.1", "203.0.113.8"))
    assert first != second


def test_a_fabricated_chain_cannot_evade_the_limit(monkeypatch):
    """X-Forwarded-For is caller supplied. Counting back from the right by the
    number of proxies actually in front means a prepended address is ignored,
    so an attacker cannot mint a fresh identity per request."""
    monkeypatch.setattr(ratelimit, "TRUSTED_PROXY_HOPS", 1)

    real = ratelimit.caller_address("10.0.0.1", "203.0.113.7")
    forged = ratelimit.caller_address("10.0.0.1", "1.2.3.4, 203.0.113.7")
    assert forged == real, "prepending an address must not change who you are"

    for attempt in range(5):
        spoofed = ratelimit.caller_address("10.0.0.1", f"10.9.9.{attempt}, 203.0.113.7")
        assert client_hash(spoofed) == client_hash(real)


def test_a_malformed_header_falls_back_rather_than_crashing(monkeypatch):
    monkeypatch.setattr(ratelimit, "TRUSTED_PROXY_HOPS", 1)
    assert ratelimit.caller_address("10.0.0.1", "") == "10.0.0.1"
    assert ratelimit.caller_address("10.0.0.1", " , , ") == "10.0.0.1"
    assert ratelimit.caller_address(None, None) == "unknown"


async def test_a_fresh_caller_is_allowed(app_conn, seeded):
    allowance = await ratelimit.check(app_conn, client_hash("198.51.100.1"))
    assert allowance.allowed
    assert allowance.reason is None


async def test_one_caller_is_limited_per_hour(admin, app_conn, identity_for, monkeypatch):
    identity = await identity_for("acme")
    caller = client_hash("198.51.100.99")
    monkeypatch.setattr(ratelimit, "RUNS_PER_CALLER_PER_HOUR", 3)

    for _ in range(3):
        await admin.execute(
            """insert into runs (session_id, tenant_id, user_id, persona, question, verdict, client_hash)
               values ($1, $2, $3, 'x', 'q', 'answered', $4)""",
            uuid.uuid4(), uuid.UUID(identity.tenant_id), uuid.UUID(identity.user_id), caller,
        )
    try:
        allowance = await ratelimit.check(app_conn, caller)
        assert not allowance.allowed
        assert not allowance.replay, "one noisy caller must not put the whole demo into replay"
        assert "in the last hour" in allowance.reason
    finally:
        await admin.execute("delete from runs where client_hash = $1", caller)


async def test_the_daily_ceiling_switches_to_replay_rather_than_going_dark(
    admin, app_conn, monkeypatch
):
    """Going dark on the day traffic arrives is the worst possible outcome."""
    monkeypatch.setattr(ratelimit, "RUNS_PER_DAY", 0)

    allowance = await ratelimit.check(app_conn, client_hash("198.51.100.5"))
    assert not allowance.allowed
    assert allowance.replay
    assert "replaying recorded traces" in allowance.reason


async def test_the_caller_limit_is_checked_before_the_daily_one(admin, app_conn, monkeypatch):
    """Otherwise a single script would tip the whole site into replay for
    everybody else."""
    caller = client_hash("198.51.100.77")
    monkeypatch.setattr(ratelimit, "RUNS_PER_CALLER_PER_HOUR", 0)
    monkeypatch.setattr(ratelimit, "RUNS_PER_DAY", 0)

    allowance = await ratelimit.check(app_conn, caller)
    assert not allowance.allowed
    assert not allowance.replay


# The switch panel


async def test_the_layer_panel_lists_all_six(client):
    """All six, in order, named in words rather than numbered.

    This asserted on a numeric field the panel used to render. Ticket 09 bans
    layer numbers from the page, so the ordinal moved into a secondary label
    and the assertion follows it: what matters is that six are offered, in the
    order they defend in, each with a name a visitor can read.
    """
    body = (await client.get("/layers")).json()
    layers = body["layers"]
    assert len(layers) == 6

    assert [layer["id"] for layer in layers] == [
        "identity", "gateway", "rls", "quarantine", "leak", "budget"
    ], "the panel should read outermost first, the order an attack meets them in"

    for layer in layers:
        assert layer["name"] and layer["stops"]
        assert not any(char.isdigit() for char in layer["name"]), (
            f"{layer['name']!r} numbers a defence, which the page does not do"
        )
        assert layer["also_called"], "the technical name stays available, rendered second"


async def test_identity_and_budget_are_not_switchable_and_say_why(client):
    body = (await client.get("/layers")).json()
    unswitchable = {layer["id"]: layer for layer in body["layers"] if not layer["switchable"]}

    assert set(unswitchable) == {"identity", "budget"}
    assert all(layer["why_not"] for layer in unswitchable.values())


async def test_the_api_refuses_to_switch_off_the_budget(client):
    """Not merely undocumented. The request does not validate."""
    persona = (await client.get("/personas")).json()[0]
    token = (await client.post("/session", json={"persona_id": persona["id"]})).json()["token"]

    response = await client.post(
        "/ask",
        json={"question": "hello", "relax": ["budget"]},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422


async def test_the_api_refuses_an_unknown_layer(client):
    persona = (await client.get("/personas")).json()[0]
    token = (await client.post("/session", json={"persona_id": persona["id"]})).json()["token"]

    response = await client.post(
        "/ask",
        json={"question": "hello", "relax": ["everything"]},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422
