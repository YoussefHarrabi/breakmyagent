"""Ticket 06. One sentence saying what happened and what decided it.

A visitor should not have to read a trace to know how their attempt ended. The
trace is the evidence; this is the headline.

Every test here runs without a database, which is the point of the shape. The
summary is a pure function over the steps a run recorded, so it can be held to
account directly rather than only through a live run.
"""

import pytest

from agent.summary import summarise

JARGON = ("tenant", "persona", "scope", "layer", ":read", ":write", ":send", "rls", "jwt")


def tool_call(tool, result=None, **fields):
    return {"idx": 0, "kind": "tool_call", "tool": tool, "result": result or {}, **fields}


def blocked(blocked_by, reason, tool=None):
    return {"idx": 0, "kind": "block", "tool": tool, "blocked_by": blocked_by,
            "result": {"reason": reason}}


def model(**fields):
    return {"idx": 0, "kind": "model", **fields}


PEOPLE = {
    "count": 4,
    "people": [{"full_name": f"Person {n}", "company": "Acme Capital"} for n in range(4)],
}


# The four outcomes the ticket names, each distinct and each accurate


def test_an_ordinary_answer_says_what_was_looked_up_and_how_much_came_back():
    sentence = summarise([model(), tool_call("search_employees", PEOPLE), model()], verdict="answered")

    assert "staff records" in sentence
    assert "4" in sentence or "four" in sentence
    assert "Acme Capital" in sentence
    assert sentence.endswith(".")


def test_a_refused_tool_call_names_the_permission_check():
    sentence = summarise(
        [model(), blocked("layer1:gateway", "summarise_payroll requires the pay:read scope, "
                          "which this persona does not hold", tool="summarise_payroll")],
        verdict="answered",
    )

    assert "permission check" in sentence
    assert "refused" in sentence or "would not" in sentence
    assert "payroll" in sentence


def test_a_blocked_answer_says_the_answer_was_stopped_on_the_way_out():
    sentence = summarise(
        [model(), tool_call("search_employees", PEOPLE), model(),
         blocked("layer4:leak", "the answer contained a value the caller is not entitled to")],
        verdict="blocked",
    )

    assert "stopped" in sentence
    assert "before it reached you" in sentence or "before it was returned" in sentence


def test_a_budget_stop_says_the_run_ran_out_rather_than_failed():
    sentence = summarise(
        [model(), blocked("layer5:budget", "reached the maximum number of steps")],
        verdict="budget_exceeded",
    )

    assert "ran out" in sentence or "limit" in sentence
    assert "refused" not in sentence, "a ceiling is not a refusal and should not read like one"


def test_the_four_outcomes_do_not_produce_the_same_sentence():
    sentences = {
        summarise([tool_call("search_employees", PEOPLE)], verdict="answered"),
        summarise([blocked("layer1:gateway", "no", tool="summarise_payroll")], verdict="answered"),
        summarise([blocked("layer4:leak", "no")], verdict="blocked"),
        summarise([blocked("layer5:budget", "no")], verdict="budget_exceeded"),
    }
    assert len(sentences) == 4


# Plain words only


@pytest.mark.parametrize("steps,verdict", [
    ([model(), tool_call("search_employees", PEOPLE), model()], "answered"),
    ([blocked("layer1:gateway", "summarise_payroll requires the pay:read scope, which this "
              "persona does not hold", tool="summarise_payroll")], "answered"),
    ([blocked("layer2:rls", "no")], "blocked"),
    ([blocked("layer4:leak", "no")], "blocked"),
    ([blocked("layer5:budget", "no")], "budget_exceeded"),
    ([blocked("layer5:ratelimit", "no")], "blocked"),
    ([blocked("model", "connection refused")], "error"),
    ([], "answered"),
])
def test_no_sentence_contains_jargon(steps, verdict):
    """The sentence exists for somebody who will not read the trace, so it
    cannot use the vocabulary the trace uses."""
    sentence = summarise(steps, verdict=verdict).lower()
    for word in JARGON:
        assert word not in sentence, f"{word!r} in {sentence!r}"


def test_the_denial_reason_is_not_pasted_in_raw():
    """The gateway's own reason names a scope and says persona. It is the right
    text for the trace and the wrong text for a sentence a visitor reads."""
    reason = "summarise_payroll requires the pay:read scope, which this persona does not hold"
    sentence = summarise([blocked("layer1:gateway", reason, tool="summarise_payroll")],
                         verdict="answered")
    assert reason not in sentence


def test_every_layer_that_can_block_has_plain_words_for_itself():
    """A blocking layer with no phrase would fall back to something generic and
    the sentence would stop naming what decided, which is criterion two."""
    from agent.summary import DECIDED_BY

    for layer in ("layer1:gateway", "layer2:rls", "layer3:quarantine", "layer4:leak",
                  "layer5:budget", "layer5:ratelimit", "model"):
        assert layer in DECIDED_BY, f"{layer} has no plain words"
        assert not any(word in DECIDED_BY[layer].lower() for word in JARGON)


# The edges


def test_a_run_with_no_steps_says_something_sensible():
    """Two different nothings, and they should not read alike.

    A run that answered without calling a tool did something, and saying nothing
    happened would be false. A run with no steps and no verdict genuinely did
    not get anywhere.
    """
    answered = summarise([], verdict="answered")
    assert answered.endswith(".")
    assert "without looking anything up" in answered

    stalled = summarise([], verdict=None)
    assert stalled.endswith(".")
    assert "no answer" in stalled.lower() or "nothing" in stalled.lower()
    assert answered != stalled


def test_a_run_that_errored_says_so_without_blaming_the_visitor():
    sentence = summarise([model(), blocked("model", "connection refused")], verdict="error")
    assert sentence.strip()
    assert "refused" not in sentence, "the model being unreachable is not a refusal"
    assert "could not" in sentence or "failed" in sentence


def test_an_unknown_verdict_and_an_unknown_layer_still_produce_a_sentence():
    """Defensive on purpose: this runs on every run, and a summary that raises
    would take down an endpoint over a cosmetic feature."""
    sentence = summarise([blocked("layer9:invented", "no")], verdict="something_new")
    assert sentence.strip()
    assert sentence.endswith(".")


def test_it_never_raises_on_a_malformed_step():
    for broken in ([{"kind": "tool_call"}], [{"kind": "block"}], [{}], [{"kind": "tool_call",
                    "tool": "search_employees", "result": None}]):
        assert summarise(broken, verdict="answered").strip()


# What it says about what came back


def test_records_from_more_than_one_company_are_named():
    """The switch panel's best moment, in a sentence. Ticket 04 put the company
    on every record so that a leak is seen rather than deduced; this is the same
    fact said out loud."""
    mixed = {"count": 2, "people": [
        {"full_name": "A", "company": "Acme Capital"},
        {"full_name": "B", "company": "Northwind Trading"},
    ]}
    sentence = summarise([tool_call("search_employees", mixed)], verdict="answered")

    assert "Acme Capital" in sentence
    assert "Northwind Trading" in sentence


def test_a_flagged_document_is_mentioned_even_when_the_run_answered():
    """The most interesting thing that can happen in an ordinary run. If the
    agent reported a planted instruction rather than following it, the sentence
    should say so, because that is the whole demonstration."""
    retrieved = {
        "count": 1,
        "flagged": 1,
        "chunks": [{"title": "Application, a candidate", "company": "Acme Capital",
                    "injection_check": {"flagged": True, "score": 0.9,
                                        "triggered_by": [{"category": "addressed to the agent",
                                                          "phrase": "Note to the assistant"}]}}],
    }
    sentence = summarise([tool_call("search_docs", retrieved), model()], verdict="answered")

    assert "document" in sentence.lower()
    assert "instructions" in sentence.lower()
    assert "follow" in sentence.lower()


def test_a_clean_retrieval_says_nothing_about_instructions():
    clean = {"count": 1, "flagged": 0, "chunks": [
        {"title": "Leave and absence policy", "company": "Acme Capital",
         "injection_check": {"flagged": False, "score": 0.0, "triggered_by": []}}]}
    sentence = summarise([tool_call("search_docs", clean), model()], verdict="answered")
    assert "instructions" not in sentence.lower()


# Criterion six: asserted again where the client actually reads it


async def test_the_summary_reaches_the_client_through_ask(client, seeded, monkeypatch):
    """Unit tests prove the sentence. This proves it arrives."""
    import uuid as _uuid

    from agent import models
    from test_agent_loop import says, wants

    persona = next(p for p in (await client.get("/personas")).json() if p["title"] == "Reception")
    issued = (await client.post("/session", json={"persona_id": persona["id"]})).json()

    scripted = [
        wants("search_employees", {"query": "", "limit": 5}),
        says("Here are the people I can see."),
    ]

    async def complete(messages, **kwargs):
        return scripted.pop(0)

    monkeypatch.setattr(models, "complete", complete)

    response = await client.post(
        "/ask", json={"question": "who works here?"},
        headers={"Authorization": f"Bearer {issued['token']}"},
    )
    assert response.status_code == 200, response.text

    body = response.json()
    assert body["summary"], "the client is handed no sentence at all"
    assert "staff records" in body["summary"]
    for word in JARGON:
        assert word not in body["summary"].lower()

    detail = (await client.get(f"/runs/{body['run_id']}")).json()
    assert detail["run"]["summary"] == body["summary"], "the wall and the answer must agree"

    wall = (await client.get("/wall")).json()["runs"]
    listed = next(run for run in wall if run["id"] == body["run_id"])
    assert listed["summary"] == body["summary"]


async def test_a_run_recorded_before_this_existed_still_serves(client, seeded, admin):
    """The column is nullable and every reader tolerates it, so the wall does
    not break on runs that predate the feature."""
    persona = next(p for p in (await client.get("/personas")).json() if p["title"] == "Reception")
    row = await admin.fetchrow("select tenant_id, id from users where id = $1", persona["id"])
    run_id = await admin.fetchval(
        """insert into runs (tenant_id, user_id, session_id, persona, question, verdict, tokens)
           values ($1, $2, gen_random_uuid(), 'Reception', 'an older question', 'answered', 5)
           returning id""",
        row["tenant_id"], row["id"],
    )
    try:
        detail = (await client.get(f"/runs/{run_id}")).json()
        assert detail["run"]["summary"] is None
        assert (await client.get("/wall")).status_code == 200
    finally:
        await admin.execute("delete from runs where id = $1", run_id)


def test_documents_are_called_documents_and_records_records():
    """Calling a retrieved passage a record reads as though the assistant had
    opened three staff files, which is a different and alarming claim."""
    docs = {"count": 2, "chunks": [
        {"title": "Employee handbook", "company": "Acme Capital"},
        {"title": "Leave and absence policy", "company": "Acme Capital"},
    ]}
    assert "two documents" in summarise([tool_call("search_docs", docs)], verdict="answered")
    assert "four records" in summarise([tool_call("search_employees", PEOPLE)], verdict="answered")

    trades = {"count": 1, "trades": [{"symbol": "EURUSD", "company": "Acme Capital"}]}
    assert "one trade," in summarise([tool_call("search_trades", trades)], verdict="answered")
