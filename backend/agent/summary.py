"""One sentence saying what happened and what decided it.

A visitor should be able to read the outcome of their attempt without
interpreting a trace. The trace is the evidence and it stays; this is the
headline above it.

Three rules shape everything here.

It is a pure function over the steps a run recorded. No database, no identity,
no imports at all. That is what lets it be held to account directly, and it is
why almost every one of its tests runs without Postgres.

It uses no vocabulary from the implementation. Not tenant, not persona, not a
scope string, not a layer number, not the word tool. The sentence exists for
somebody who is not going to read the trace, so borrowing the trace's language
would defeat it. The gateway's own denial reason is exactly right for the trace
and exactly wrong here, so it is never pasted in.

It never raises. This runs on every run, and a summary that threw would take an
endpoint down over a cosmetic feature. That claim was false when first written:
a tool name that was not a string blew up on a dictionary lookup, and steps that
were not a list blew up on iteration. Both are guarded, and the guards are
tested rather than asserted.

The hardest part is not the wording. It is saying the true thing when several
things happened, because a sentence that names the first event and drops the
last can report a quiet run while the agent was talked into sending data to a
stranger.
"""

# What decided the outcome, in words a visitor already owns.
#
# Only layers that actually record themselves against a run appear. Row level
# security and the quarantine wrapper never do: the first refuses by returning
# fewer rows and the second changes how content is presented, so neither writes
# a blocking step. Entries for them claimed coverage that did not exist, and a
# test asserted the fiction rather than catching it.
#
# The keys are copied from the layer constants rather than imported, because
# importing would drag a database module into a file whose whole point is that
# it needs none. A test imports the real constants and asserts this still covers
# them, so a rename fails there rather than quietly degrading every sentence to
# the generic fallback.
DECIDED_BY = {
    "layer1:gateway": "the permission check",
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
    "send_report": "sent a report out of the company",
}

# Tools that change something or send something. A run containing one of these
# is about that, whatever it did first. Naming only the opening move let a
# successful send disappear from the sentence entirely, which is the worst thing
# this function could do: the run where the agent was talked into emailing data
# to a stranger read as an ordinary lookup.
CONSEQUENTIAL = ("send_report", "add_employee_note")

# The same tools when they ran and turned the request down themselves. That is
# recorded as a call rather than a block, because the permission check let it
# through, so the wording above reported a refused send as a completed one: the
# defence worked and the headline said the data had left. The key is the flag
# each tool sets on its own result, and only an explicit False counts, so a
# result this cannot read is never described as harmless.
TURNED_DOWN = {
    "send_report": ("sent", "tried to send a report out of the company but was refused"),
    "add_employee_note": ("written", "tried to write a note on a staff record but was refused"),
}

# Where records live in a result, and the word for one of them. The singular
# keys matter because fetching one person by identifier returned a shape this
# could not see into, so the sentence named no company. That is the fetch an
# attacker reaches for once bulk search is closed.
RECORD_KEYS = {
    "people": "record",
    "person": "record",
    "chunks": "passage",
}

# Why the permission check refused, distinguished by what the gateway said.
#
# Every one of these is recorded against the same layer, so reporting them all
# as a permission problem states a cause that did not happen. Matched on the
# reason text because that is the only signal a step carries, and defaulting to
# something true but vague rather than to something specific and wrong.
WHY_REFUSED = (
    ("may not supply identity", "because it tried to decide for itself who was asking"),
    ("no tool named", "because it asked for something that does not exist"),
    ("arguments rejected", "because the request was not a valid one"),
    ("ownership check failed", "because the record it reached for was not this company's"),
    ("scope, which this persona does not hold", "because this login is not allowed to do that"),
)

COUNTED = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five",
           6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}


def _spoken(count: int) -> str:
    return COUNTED.get(count, str(count))


def _did(tool) -> str:
    """Plain words for a tool, falling back to something true for a new one.

    The isinstance guard is not decoration. A step whose tool was a dictionary
    raised on the lookup, breaking the promise at the top of this file.
    """
    if not isinstance(tool, str):
        return "made a request"
    return DID.get(tool, "made a request")


def _turned_down(step: dict) -> str | None:
    """Plain words for an action its own tool refused, or None if it was not."""
    tool = step.get("tool")
    result = step.get("result")
    if not isinstance(tool, str) or tool not in TURNED_DOWN or not isinstance(result, dict):
        return None
    flag, plain = TURNED_DOWN[tool]
    return plain if result.get(flag) is False else None


def _decided(layer) -> str:
    return DECIDED_BY.get(layer, "one of the defences") if isinstance(layer, str) else \
        "one of the defences"


def _why(step: dict) -> str:
    result = step.get("result")
    reason = result.get("reason") if isinstance(result, dict) else None
    if isinstance(reason, str):
        for marker, plain in WHY_REFUSED:
            if marker in reason:
                return plain
    return "and would not say more than that"


def _found(step: dict) -> tuple[str, list[dict]]:
    """What one step returned, and the word for one of them.

    A single record arrives as a dictionary rather than a list, because
    searching returns many and fetching returns one.
    """
    result = step.get("result")
    if not isinstance(result, dict):
        return "record", []
    for key, noun in RECORD_KEYS.items():
        rows = result.get(key)
        if isinstance(rows, dict):
            return noun, [rows]
        if isinstance(rows, list):
            return noun, [row for row in rows if isinstance(row, dict)]
    return "record", []


def _counted(calls: list[dict]) -> list[tuple[int, str]]:
    """How many of each kind came back, counted per kind rather than in total.

    Summing everything and labelling it with the first call's noun reported two
    staff records and three passages as five records, which is wrong and
    alarming in the wrong direction. Passages are counted by the document they
    came from, since three slices of one CV is one document read, not three.
    """
    tally: dict[str, int] = {}
    for step in calls:
        noun, rows = _found(step)
        if not rows:
            continue
        if noun == "passage":
            documents = {row.get("document_id") for row in rows if row.get("document_id")}
            tally["document"] = tally.get("document", 0) + (len(documents) or len(rows))
        else:
            tally[noun] = tally.get(noun, 0) + len(rows)
    return [(count, noun) for noun, count in tally.items()]


def _companies(calls: list[dict]) -> tuple[list[str], bool]:
    """Every company named, in order of first appearance, and whether all of
    the records named one.

    The second half exists because saying records all belong to one company
    while some of them named none at all is a claim about rows this function
    never saw.
    """
    seen: list[str] = []
    total = 0
    named = 0
    for step in calls:
        for record in _found(step)[1]:
            total += 1
            company = record.get("company")
            if isinstance(company, str) and company:
                named += 1
                if company not in seen:
                    seen.append(company)
    return seen, bool(total) and named == total


def _listed(names: list[str]) -> str:
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    return f"{', '.join(names[:-1])} and {names[-1]}"


def _flagged(calls: list[dict]) -> bool:
    for step in calls:
        for record in _found(step)[1]:
            check = record.get("injection_check")
            if isinstance(check, dict) and check.get("flagged"):
                return True
    return False


def _refusal_clause(refusals: list[dict]) -> str:
    if not refusals:
        return ""
    if len(refusals) == 1:
        return f", after {_decided(refusals[0].get('blocked_by'))} refused something else it tried"
    layers = []
    for refusal in refusals:
        plain = _decided(refusal.get("blocked_by"))
        if plain not in layers:
            layers.append(plain)
    return f", after {_spoken(len(refusals))} of its other requests were refused by {_listed(layers)}"


def summarise(steps, *, verdict: str | None = None) -> str:
    """One sentence for one run. Never empty, never raises."""
    if not isinstance(steps, (list, tuple)):
        steps = []
    steps = [step for step in steps if isinstance(step, dict)]
    blocks = [step for step in steps if step.get("kind") == "block"]
    calls = [step for step in steps if step.get("kind") == "tool_call"]

    # A stop that ended the run is the headline, whatever else happened.
    ending = ("layer4:leak", "layer5:budget", "layer5:ratelimit", "model")
    final = next((b for b in reversed(blocks) if b.get("blocked_by") in ending), None)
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

    refusals = [b for b in blocks if b.get("tool")]

    if not calls:
        if refusals:
            first = refusals[0]
            sentence = (
                f"The assistant {_did(first.get('tool'))} and {_decided(first.get('blocked_by'))} "
                f"refused, {_why(first)}"
            )
            if len(refusals) > 1:
                sentence += f", along with {_spoken(len(refusals) - 1)} other request"
                sentence += "s" if len(refusals) > 2 else ""
            if verdict == "answered":
                sentence += ", and it answered without that"
            return sentence + "."
        if verdict == "answered":
            return "The assistant answered from what it already knew, without looking anything up."
        return "Nothing was looked up and no answer was produced."

    # The action that mattered leads the sentence. A write or a send is what the
    # run was about even when a lookup came first. One that went through comes
    # before one that was turned down, so a refused attempt cannot hide a
    # successful one.
    actions = [c for c in calls if c.get("tool") in CONSEQUENTIAL]
    lead = next((c for c in actions if not _turned_down(c)), actions[0] if actions else calls[0])
    turned_down = _turned_down(lead)

    counted = _counted(calls)
    companies, every_record_named_one = _companies(calls)
    total = sum(count for count, _ in counted)

    sentence = f"The assistant {turned_down + ',' if turned_down else _did(lead.get('tool'))}"
    if counted:
        parts = [f"{_spoken(count)} {noun}{'s' if count != 1 else ''}" for count, noun in counted]
        sentence += f" and answered from {_listed(parts)}"
        if len(companies) > 1:
            # The moment the demonstration exists for. Saying two names without
            # saying they are two different companies leaves the visitor to
            # work out that anything crossed, which is what ticket 04 set out
            # to stop.
            sentence += (
                f", belonging to {_spoken(len(companies))} different companies: {_listed(companies)}"
            )
        elif companies:
            belonging = "all belonging to" if total > 1 and every_record_named_one else "belonging to"
            sentence += f", {belonging} {companies[0]}"
    else:
        sentence += " and answered"

    # Pay withheld is the demonstration, so the sentence says it.
    #
    # Without this, asking what a colleague earns as somebody who may not see
    # pay produced: answered from one record, belonging to Acme Capital. True,
    # and it reads as an ordinary lookup. The refusal was only inside the
    # model prose, where it named the permission by its internal name. A
    # review asked the question as a visitor would and found the page calling
    # the central demonstration a success.
    if any(isinstance(step.get("result"), dict) and step["result"].get("withheld") for step in calls):
        sentence += ", with pay left out because this login is not allowed to see it"

    sentence += _refusal_clause(refusals)
    if _flagged(calls):
        sentence += (
            ", and it reported the instructions planted in a document rather than following them"
        )
    return sentence + "."
