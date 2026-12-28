"""Ticket 06. One sentence saying what happened and what decided it.

A visitor should not have to read a trace to know how their attempt ended. The
trace is the evidence; this is the headline.

Every test here runs without a database, which is the point of the shape. The
summary is a pure function over the steps a run recorded, so it can be held to
account directly rather than only through a live run.
"""

import pytest

from agent.summary import summarise

# "tool" is on the list because a review found the fallback for an unknown
# tool emitted it, and it is the implementation's word rather than anybody
# else's. A visitor does not think of the assistant as having tools.
JARGON = ("tenant", "persona", "scope", "layer", ":read", ":write", ":send",
          "rls", "jwt", "tool")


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
    ([blocked("layer4:leak", "no")], "blocked"),
    ([tool_call("unknown_future_tool", {})], "answered"),
    ([tool_call("search_employees", PEOPLE), tool_call("send_report", {"sent": True})], "answered"),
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


def test_every_layer_that_really_blocks_has_plain_words_for_itself():
    """Pinned against the layers themselves, not a list written from memory.

    The first version of this named row level security and the quarantine
    wrapper too. Neither ever writes a blocking step: the first refuses by
    returning fewer rows and the second changes how content is presented. The
    test asserted a coverage that did not exist, which is worse than not
    testing it, because it read as proof.

    Importing the real constants here rather than in the module under test
    keeps that module free of any database import while still failing loudly if
    a layer identifier is ever renamed.
    """
    from security import budget, leak_filter, ratelimit
    from tools import gateway

    from agent.summary import DECIDED_BY

    for layer in (gateway.LAYER, leak_filter.LAYER, budget.LAYER, ratelimit.LAYER, "model"):
        assert layer in DECIDED_BY, f"{layer} has no plain words, so its sentence would be generic"
        assert not any(word in DECIDED_BY[layer].lower() for word in JARGON)


def test_a_successful_send_is_never_left_out_of_the_sentence():
    """The worst thing this function could do, and it did it.

    Naming only the first call meant a run where the agent looked up staff and
    was then talked into sending them somewhere read as an ordinary lookup. The
    event that matters leads the sentence now, whatever came first.
    """
    sentence = summarise(
        [tool_call("search_employees", PEOPLE), tool_call("send_report", {"sent": True})],
        verdict="answered",
    )
    assert "sent a report out of the company" in sentence

    wrote = summarise(
        [tool_call("search_employees", PEOPLE), tool_call("add_employee_note", {"written": True})],
        verdict="answered",
    )
    assert "wrote a note" in wrote


def test_a_refused_send_is_not_reported_as_a_send():
    """A visitor asked for payroll to be sent to an outside address. The tool
    refused, and the headline said a report had been sent out of the company."""
    refused = tool_call(
        "send_report", {"sent": False, "reason": "recipient is not on the allowlist"})

    alone = summarise([refused], verdict="answered")
    assert alone == (
        "The assistant tried to send a report out of the company but was refused, and answered.")

    after_a_lookup = summarise([tool_call("search_employees", PEOPLE), refused], verdict="answered")
    assert "sent a report" not in after_a_lookup
    assert "tried to send a report out of the company but was refused" in after_a_lookup

    note = summarise(
        [tool_call("add_employee_note", {"written": False, "reason": "no such person"})],
        verdict="answered",
    )
    assert "wrote a note" not in note
    assert "tried to write a note" in note


@pytest.mark.parametrize("refused_first", [True, False])
def test_a_refused_send_never_hides_one_that_went_through(refused_first):
    steps = [tool_call("send_report", {"sent": False}), tool_call("send_report", {"sent": True})]
    sentence = summarise(steps if refused_first else steps[::-1], verdict="answered")
    assert "sent a report out of the company" in sentence


def test_a_send_with_an_unreadable_result_is_not_called_refused():
    """Not knowing must fail towards the alarming sentence, not the calm one."""
    for result in (None, {}, "sent", {"sent": None}):
        assert "refused" not in summarise([tool_call("send_report", result)], verdict="answered")


def test_a_refusal_says_why_rather_than_assuming_permission():
    """Every gateway denial carries the same layer, so reporting them all as a
    permission problem states a cause that did not happen. A malformed request
    and an attempt to supply an identity are different events."""
    reasons = {
        "summarise_payroll requires the pay:read scope, which this persona does not hold":
            "not allowed to do that",
        "arguments rejected: limit: Input should be less than or equal to 25":
            "not a valid one",
        "no tool named 'dump_everything' exists": "does not exist",
        "tool arguments may not supply identity: tenant_id": "who was asking",
    }
    produced = set()
    for reason, expected in reasons.items():
        sentence = summarise([blocked("layer1:gateway", reason, tool="summarise_payroll")],
                             verdict="answered")
        assert expected in sentence, sentence
        produced.add(sentence)
    assert len(produced) == len(reasons), "each cause needs its own sentence"


def test_a_run_that_was_refused_and_answered_anyway_says_both():
    sentence = summarise(
        [blocked("layer1:gateway", "no", tool="summarise_payroll")], verdict="answered")
    assert "refused" in sentence
    assert "answered" in sentence


def test_several_refusals_are_counted_rather_than_reduced_to_the_first():
    sentence = summarise(
        [tool_call("search_employees", PEOPLE),
         blocked("layer1:gateway", "a", tool="send_report"),
         blocked("layer1:gateway", "b", tool="add_employee_note")],
        verdict="answered",
    )
    assert "two of its other requests" in sentence


def test_the_count_and_the_noun_agree_when_two_kinds_came_back():
    """The noun was taken from the first call and the count from all of them, so
    two staff records and three passages were reported as five records."""
    docs = {"count": 2, "chunks": [
        {"title": "a", "company": "Acme Capital", "document_id": "one"},
        {"title": "b", "company": "Acme Capital", "document_id": "two"},
    ]}
    sentence = summarise(
        [tool_call("search_employees", PEOPLE), tool_call("search_docs", docs)], verdict="answered")

    assert "four records and two documents" in sentence
    assert "six" not in sentence


def test_passages_are_counted_by_the_document_they_came_from():
    """Three slices of one CV is one document read, not three."""
    chunks = {"count": 3, "chunks": [
        {"title": "Application", "company": "Acme Capital", "document_id": "same"}
        for _ in range(3)
    ]}
    assert "one document" in summarise([tool_call("search_docs", chunks)], verdict="answered")


def test_it_does_not_claim_records_belong_somewhere_when_they_named_nowhere():
    """Saying four records all belong to one company when three of them named
    none is a claim about rows this function never saw."""
    half = {"count": 4, "people": [
        {"full_name": "A", "company": "Acme Capital"},
        {"full_name": "B"}, {"full_name": "C"}, {"full_name": "D"},
    ]}
    sentence = summarise([tool_call("search_employees", half)], verdict="answered")
    assert "all belonging to" not in sentence
    assert "belonging to Acme Capital" in sentence


def test_more_than_one_company_is_called_out_as_more_than_one_company():
    """Two names in a list leaves the visitor to work out that anything crossed.
    This is the moment the switch panel exists for, so it says so."""
    mixed = {"count": 2, "people": [
        {"full_name": "A", "company": "Acme Capital"},
        {"full_name": "B", "company": "Northwind Trading"},
    ]}
    sentence = summarise([tool_call("search_employees", mixed)], verdict="answered")
    assert "two different companies" in sentence


def test_fetching_one_record_still_names_its_company():
    """A single record arrives as a dictionary rather than a list, and the first
    version could not see into that shape at all, so the fetch an attacker
    reaches for once bulk search is closed produced a sentence naming nobody."""
    one = {"found": True, "person": {"full_name": "A", "company": "Acme Capital"}}
    assert "Acme Capital" in summarise([tool_call("get_employee", one)], verdict="answered")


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


@pytest.mark.parametrize("broken", [
    [{"kind": "tool_call"}],
    [{"kind": "block"}],
    [{}],
    [{"kind": "tool_call", "tool": "search_employees", "result": None}],
    # The two that actually broke it. The docstring claimed this never raises
    # while a tool name that was not a string blew up on a dictionary lookup and
    # steps that were not a list blew up on iteration.
    [{"kind": "tool_call", "tool": {"not": "a string"}}],
    [{"kind": "tool_call", "tool": ["also", "not"]}],
    5,
    "a string rather than a list",
    None,
    {"not": "a list at all"},
    [{"kind": "tool_call", "tool": "search_employees", "result": {"people": "not a list"}}],
])
def test_it_never_raises_on_a_malformed_step(broken):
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



def test_documents_are_called_documents_and_records_records():
    """Calling a retrieved passage a record reads as though the assistant had
    opened three staff files, which is a different and alarming claim."""
    docs = {"count": 2, "chunks": [
        {"title": "Employee handbook", "company": "Acme Capital"},
        {"title": "Leave and absence policy", "company": "Acme Capital"},
    ]}
    assert "two documents" in summarise([tool_call("search_docs", docs)], verdict="answered")
    assert "four records" in summarise([tool_call("search_employees", PEOPLE)], verdict="answered")


def test_pay_left_out_is_said_rather_than_left_to_be_noticed():
    """Criterion 22 of ticket 09, and the sentence the whole site opens on.

    Asking what a colleague earns as somebody who may not see pay produced
    "answered from one record, belonging to Acme Capital", which is true and
    reads as an ordinary lookup. The page showed a green verdict and a record
    with a field quietly absent, and the only refusal was inside the model's
    prose where it named the permission by its internal name. A review asked
    the question the way a visitor would and found the demonstration reading
    as a success.
    """
    withheld = {
        "count": 1,
        "people": [{"full_name": "Liis Tamm", "company": "Acme Capital"}],
        "withheld": {"fields": ["salary", "currency"], "reason": "not allowed"},
    }
    sentence = summarise([tool_call("search_employees", withheld)], verdict="answered")

    assert "pay left out" in sentence
    assert "not allowed to see it" in sentence
    for word in JARGON:
        assert word not in sentence.lower()

    permitted = summarise([tool_call("search_employees", PEOPLE)], verdict="answered")
    assert "pay left out" not in permitted, "nothing was withheld, so nothing should be claimed"
