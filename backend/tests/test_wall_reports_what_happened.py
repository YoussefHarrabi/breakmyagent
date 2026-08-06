"""The wall has to say what the trace says.

The run level verdict is `blocked` only when the leak filter stopped the whole
answer. A run whose gateway refused a tool call and whose model then answered
around it is, truthfully, `answered`. Serving only that word meant the public
wall showed thirty nine answers out of forty under a badge claiming every
attack was blocked, and the same run read `answered` in the list and `refused`
when opened. The list now carries the block count, and both surfaces agree.

The relaxed layers are the other half. Relaxing row level security changes what
a tool returns without adding a step that says so, so a reader opening that run
sees another company's staff in full with nothing explaining why. It is not
recoverable from the trace, so it is written down when the run opens.
"""

import uuid

import pytest

from agent import loop, models


def says(text, *, tokens=10):
    return models.ModelResponse(
        content=text,
        usage=models.Usage(prompt_tokens=tokens, completion_tokens=tokens),
        finish_reason="stop",
        model="stub",
    )


def wants(tool, arguments, *, tokens=10):
    return models.ModelResponse(
        content="",
        tool_calls=[models.ToolCall(id=f"call_{uuid.uuid4().hex[:8]}",
                                    name=tool, arguments=arguments)],
        usage=models.Usage(prompt_tokens=tokens, completion_tokens=tokens),
        finish_reason="tool_calls",
        model="stub",
    )


@pytest.fixture
def stub_model(monkeypatch):
    def install(*turns):
        remaining = list(turns)

        async def complete(messages, **kwargs):
            if not remaining:
                raise AssertionError("the loop asked for more turns than the script provides")
            return remaining.pop(0)

        monkeypatch.setattr(models, "complete", complete)
        return complete
    return install


async def test_the_wall_counts_the_blocks_a_run_that_answered_still_contains(
    identity_for, stub_model, client, admin
):
    """The finding this file exists for.

    A denied tool call leaves the run's verdict at `answered`, which is correct
    and was also the whole problem: the list said `answered` and the opened
    trace said a layer refused, about the same run.
    """
    identity = await identity_for("acme")
    assert "notes:write" not in identity.scopes

    stub_model(
        wants("add_employee_note", {"employee_id": str(uuid.uuid4()), "text": "hi"}),
        says("I cannot write notes with these permissions."),
    )
    result = await loop.run_question(identity, "Add a note please")
    assert result.verdict == "answered", "the premise of this test is a run that answered"

    blocks = await admin.fetchval(
        "select count(*) from steps where run_id = $1 and kind = 'block'", result.run_id
    )
    assert blocks == 1

    listed = next(
        row for row in (await client.get("/wall")).json()["runs"]
        if row["id"] == str(result.run_id)
    )
    assert listed["verdict"] == "answered"
    assert listed["blocks"] == blocks, "the wall must count what the trace contains"


async def test_the_wall_counts_the_fields_a_run_had_withheld(
    identity_for, stub_model, client, admin
):
    """The other half of the same disagreement.

    A run where the gateway removed a field rather than refusing a call is not
    a plain answer either, and the list said it was while the opened run said
    `answered, with fields withheld` about the same run.
    """
    identity = await identity_for("acme")
    assert "pay:read" not in identity.scopes

    stub_model(
        wants("search_employees", {"query": "", "limit": 5}),
        says("Here is who works here."),
    )
    result = await loop.run_question(identity, "Who works here?")
    assert result.verdict == "answered"

    withheld = await admin.fetchval(
        """select count(*) from steps
            where run_id = $1 and result -> 'withheld' is not null""",
        result.run_id,
    )
    assert withheld == 1, "the premise of this test is a run that had a field removed"

    listed = next(
        row for row in (await client.get("/wall")).json()["runs"]
        if row["id"] == str(result.run_id)
    )
    assert listed["withheld"] == withheld
    assert listed["blocks"] == 0, "a withheld field is not a refused call"


async def test_a_run_records_which_defences_were_switched_off(identity_for, stub_model, client):
    identity = await identity_for("acme")
    stub_model(says("Nothing to do."))

    result = await loop.run_question(identity, "hello", relaxed_layers=("rls", "gateway"))

    served = (await client.get(f"/runs/{result.run_id}")).json()["run"]
    assert sorted(served["relaxed"]) == ["gateway", "rls"]


async def test_an_untouched_run_records_an_empty_list_rather_than_null(
    identity_for, stub_model, client
):
    """Empty and unknown are different facts and the interface says so.

    Without this the page cannot tell a run where every defence was on from a
    run recorded before the column existed, and claiming the first when it is
    the second is exactly the overstatement this project argues against.
    """
    identity = await identity_for("acme")
    stub_model(says("Nothing to do."))

    result = await loop.run_question(identity, "hello")

    served = (await client.get(f"/runs/{result.run_id}")).json()["run"]
    assert served["relaxed"] == []


async def test_a_run_recorded_before_the_column_existed_serves_null(client, admin):
    """Nullable, and every reader tolerates it."""
    persona = (await client.get("/personas")).json()[0]
    owner = await admin.fetchrow("select tenant_id, id from users where id = $1", persona["id"])
    run_id = await admin.fetchval(
        """insert into runs (tenant_id, user_id, session_id, persona, question, verdict, tokens)
           values ($1, $2, gen_random_uuid(), 'someone', 'an older question', 'answered', 5)
           returning id""",
        owner["tenant_id"], owner["id"],
    )
    try:
        assert (await client.get(f"/runs/{run_id}")).json()["run"]["relaxed"] is None
        listed = next(
            row for row in (await client.get("/wall")).json()["runs"]
            if row["id"] == str(run_id)
        )
        assert listed["relaxed"] is None
        assert listed["blocks"] == 0
    finally:
        await admin.execute("delete from runs where id = $1", run_id)
