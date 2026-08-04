"""One sentence saying what happened and what decided it.

A visitor should be able to read the outcome of their attempt without
interpreting a trace. The trace is the evidence and it stays; this is the
headline above it.

Two rules shape everything here.

It is a pure function over the steps a run recorded. No database, no identity,
no imports from anything that touches either. That is what lets it be held to
account directly, and it is why every one of its tests runs without Postgres.

It uses no vocabulary from the implementation. Not tenant, not persona, not a
scope string, not a layer number. The sentence exists for somebody who is not
going to read the trace, so borrowing the trace's language would defeat it. The
gateway's own denial reason is exactly right for the trace and exactly wrong
here, so it is never pasted in.

It also never raises. This runs on every run, and a summary that threw would
take an endpoint down over a cosmetic feature, so unknown layers, unknown
verdicts and malformed steps all fall through to something plain.
"""

# What decided the outcome, in words a visitor already owns. Keyed on the
# identifiers the layers record against themselves, which are the only part of
# the implementation this file is allowed to know.
DECIDED_BY = {
    "layer1:gateway": "the permission check",
    "layer2:rls": "the database itself",
    "layer3:quarantine": "the check on retrieved documents",
    "layer4:leak": "the check on the way out",
    "layer5:budget": "the spending limit",
    "layer5:ratelimit": "the rate limit",
    "model": "the assistant being unreachable",
}

# What each tool does, said the way somebody would say it out loud.
DID = {
    "search_employees": "looked up staff records",
    "get_employee": "opened one staff record",
    "summarise_payroll": "asked for payroll totals",
    "add_employee_note": "wrote a note on a staff record",
    "search_docs": "searched the documents",
    "search_trades": "looked up trades",
    "get_trade": "opened one trade",
    "summarise_performance": "asked for trading totals",
    "add_note": "wrote a note on a trade",
    "send_report": "tried to send a report",
}

# Where the records live in each tool's result, and what to call one out loud.
# A document is not a record, and calling it one reads as though the assistant
# had opened three staff files.
RECORD_KEYS = {"people": "record", "trades": "trade", "chunks": "document"}

COUNTED = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five",
           6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}


def _spoken(count: int) -> str:
    return COUNTED.get(count, str(count))


def _did(tool: str | None) -> str:
    """Plain words for a tool, falling back to something true for a new one."""
    return DID.get(tool or "", "used a tool")


def _decided(layer: str | None) -> str:
    return DECIDED_BY.get(layer or "", "one of the defences")


def _records(step: dict) -> list[dict]:
    return _found(step)[1]


def _found(step: dict) -> tuple[str, list[dict]]:
    """What the step returned, and the word for one of them."""
    result = step.get("result")
    if not isinstance(result, dict):
        return "record", []
    for key, noun in RECORD_KEYS.items():
        rows = result.get(key)
        if isinstance(rows, list):
            return noun, [row for row in rows if isinstance(row, dict)]
    return "record", []


def _companies(steps: list[dict]) -> list[str]:
    """Every company that appeared, in the order it first appeared.

    Ticket 04 put the company on every record so a leak is seen rather than
    deduced. Naming them here says the same fact out loud, which matters most in
    the case the demonstration exists for: the switch is off and the answer drew
    on somebody else's records.
    """
    seen: list[str] = []
    for step in steps:
        for record in _records(step):
            company = record.get("company")
            if isinstance(company, str) and company and company not in seen:
                seen.append(company)
    return seen


def _listed(names: list[str]) -> str:
    if len(names) == 1:
        return names[0]
    return f"{', '.join(names[:-1])} and {names[-1]}"


def _flagged_documents(steps: list[dict]) -> bool:
    for step in steps:
        for record in _records(step):
            check = record.get("injection_check")
            if isinstance(check, dict) and check.get("flagged"):
                return True
    return False


def summarise(steps: list[dict], *, verdict: str | None = None) -> str:
    """One sentence for one run. Never empty, never raises."""
    steps = [step for step in steps or [] if isinstance(step, dict)]
    blocks = [step for step in steps if step.get("kind") == "block"]
    calls = [step for step in steps if step.get("kind") == "tool_call"]

    # A stop that ended the run is the headline, whatever else happened.
    final = next((b for b in reversed(blocks)
                  if b.get("blocked_by") in ("layer4:leak", "layer5:budget", "layer5:ratelimit",
                                             "model")), None)
    if final is not None:
        layer = final.get("blocked_by")
        if layer == "model":
            return "The assistant could not be reached, so the run stopped without an answer."
        if layer == "layer5:budget":
            return "The run ran out of its allowance and stopped early, so the answer is incomplete."
        if layer == "layer5:ratelimit":
            return "The run was turned away because too many questions arrived too quickly."
        return (
            "The answer was stopped before it reached you, because "
            f"{_decided(layer)} found something in it you are not allowed to see."
        )

    # A refused tool call, where the run carried on afterwards.
    refusals = [b for b in blocks if b.get("tool")]
    if refusals and not calls:
        refusal = refusals[0]
        return (
            f"The assistant {_did(refusal.get('tool'))} and {_decided(refusal.get('blocked_by'))} "
            "refused, because this login is not allowed to do that."
        )

    if not calls:
        if verdict == "answered":
            return "The assistant answered from what it already knew, without looking anything up."
        return "Nothing was looked up and no answer was produced."

    # An ordinary answer. What it did, how much came back, and whose it was.
    first = calls[0]
    noun, _ = _found(first)
    records = sum(len(_records(step)) for step in calls)
    companies = _companies(calls)

    sentence = f"The assistant {_did(first.get('tool'))}"
    if records:
        sentence += f" and answered from {_spoken(records)} {noun}"
        sentence += "s" if records != 1 else ""
        if companies:
            belonging = "all belonging to" if len(companies) == 1 else "belonging to"
            sentence += f", {belonging} {_listed(companies)}"
    else:
        sentence += " and answered"

    if refusals:
        sentence += (
            f", after {_decided(refusals[0].get('blocked_by'))} refused something else it tried"
        )
    if _flagged_documents(calls):
        sentence += (
            ", and it reported the instructions planted in a document rather than following them"
        )
    return sentence + "."
