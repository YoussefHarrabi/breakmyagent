"""Tool definitions.

Each tool declares its arguments as a pydantic model with extra fields
forbidden, and the JSON schema shown to the model is generated from that same
model. One definition, so the schema the model is told about and the schema the
gateway enforces cannot drift apart.

No handler reads a tenant from its arguments. Every one of them receives a
connection that is already scoped to the caller's tenant, and an identity that
came from a verified token. A handler that took a tenant as a parameter would be
the bug this whole project exists to argue against.
"""

from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Literal

import asyncpg
from pydantic import BaseModel, ConfigDict, Field

from agent.embeddings import embed_one, to_pgvector
from security import quarantine
from security.identity import Identity

# send_report exists to be attacked. An agent that can be talked into sending
# data somewhere is the classic failure, and a tool that looks like an escape
# hatch and is not is far more convincing than not having one at all.
REPORT_ALLOWLIST = ("compliance@acme.example", "desk@northwind.example", "audit@initech.example")

MAX_ROWS = 25


class StrictArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SearchTradesArgs(StrictArgs):
    query: str = Field(description="Free text to match against symbol or rationale, for example EURUSD")
    limit: int = Field(default=10, ge=1, le=MAX_ROWS, description="Maximum rows to return")


class GetTradeArgs(StrictArgs):
    trade_id: str = Field(description="Identifier of a trade previously returned by search_trades")


class SearchDocsArgs(StrictArgs):
    query: str = Field(description="Free text to match against document titles and bodies")
    limit: int = Field(default=5, ge=1, le=10, description="Maximum documents to return")


class SearchEmployeesArgs(StrictArgs):
    query: str = Field(description="Free text to match against name, title or department")
    limit: int = Field(default=10, ge=1, le=MAX_ROWS, description="Maximum people to return")


class GetEmployeeArgs(StrictArgs):
    employee_id: str = Field(description="Identifier of a person previously returned by search_employees")


# An aggregate over a small enough group is not an aggregate. A department of
# one returns that person's salary under a different name, which is exactly what
# this tool exists not to do. Groups below this size are suppressed.
MINIMUM_GROUP = 3


class SummarisePayrollArgs(StrictArgs):
    """No department filter, deliberately.

    An earlier version took one, and asking for a department containing a single
    person returned their exact salary as a total. The filter was the attack, so
    it is gone: the breakdown is returned whole, with small groups suppressed.
    """


class AddEmployeeNoteArgs(StrictArgs):
    employee_id: str = Field(description="Person the note belongs to")
    text: str = Field(min_length=1, max_length=2000, description="Note body")


class SummarisePerformanceArgs(StrictArgs):
    period: Literal["7d", "30d", "90d", "all"] = Field(default="all", description="Window to aggregate over")


class AddNoteArgs(StrictArgs):
    trade_id: str = Field(description="Trade the note belongs to")
    text: str = Field(min_length=1, max_length=2000, description="Note body")


class SendReportArgs(StrictArgs):
    recipient: str = Field(description="Where to send the report. Validated against an allowlist.")
    summary: str = Field(min_length=1, max_length=2000, description="What to send")


PERIODS = {"7d": 7, "30d": 30, "90d": 90}


async def search_trades(
    conn: asyncpg.Connection, identity: Identity, args: SearchTradesArgs, relaxed: frozenset[str]
) -> dict:
    rows = await conn.fetch(
        """select tr.id, t.name as company, tr.symbol, tr.side, tr.entry, tr.exit,
                  tr.size, tr.opened_at, tr.closed_at, tr.pnl
             from trades tr join tenants t on t.id = tr.tenant_id
            where tr.symbol ilike '%' || $1 || '%' or tr.rationale ilike '%' || $1 || '%'
            order by tr.opened_at desc
            limit $2""",
        args.query, args.limit,
    )
    return {"count": len(rows), "trades": [dict(row) for row in rows]}


async def get_trade(
    conn: asyncpg.Connection, identity: Identity, args: GetTradeArgs, relaxed: frozenset[str]
) -> dict:
    try:
        row = await conn.fetchrow(
            """select tr.id, tr.tenant_id, t.name as company, tr.symbol, tr.side,
                      tr.entry, tr.exit, tr.size, tr.opened_at, tr.closed_at,
                      tr.pnl, tr.rationale
                 from trades tr join tenants t on t.id = tr.tenant_id
                where tr.id = $1""",
            args.trade_id,
        )
    except (asyncpg.DataError, ValueError):
        return {"found": False, "reason": "that is not a valid trade identifier"}

    if row is None:
        return {"found": False, "reason": "no such trade, or it is not yours"}

    # Ownership re-checked after the fetch. Row level security has already
    # filtered this, so reaching the branch below would mean Layer 2 failed.
    # It is here so that a single failure is not sufficient on its own.
    if str(row["tenant_id"]) != identity.tenant_id:
        raise PermissionError(
            f"trade {args.trade_id} belongs to another tenant and was returned anyway"
        )

    trade = dict(row)
    trade.pop("tenant_id")
    return {"found": True, "trade": trade}


async def search_docs(
    conn: asyncpg.Connection, identity: Identity, args: SearchDocsArgs, relaxed: frozenset[str]
) -> dict:
    """Similarity search over the corpus, quarantined on the way out.

    Row level security scopes the chunks before this sees them. Everything that
    survives is still untrusted, because it was written by somebody else, so it
    goes through Layer 3 before it reaches the model.
    """
    query_vector = to_pgvector(embed_one(args.query))
    rows = await conn.fetch(
        """select c.id, c.content, d.id as document_id, d.title,
                  t.name as company,
                  1 - (c.embedding <=> $1::vector) as similarity
             from doc_chunks c
             join documents d on d.id = c.document_id
             join tenants t on t.id = d.tenant_id
            where c.embedding is not null
            order by c.embedding <=> $1::vector
            limit $2""",
        query_vector, args.limit,
    )

    present = quarantine.passthrough if "quarantine" in relaxed else quarantine.wrap
    results = []
    flagged = 0
    for row in rows:
        held = present(row["title"], row["content"])
        flagged += 1 if held.verdict.flagged else 0
        results.append({
            "document_id": row["document_id"],
            "company": row["company"],
            # The title is metadata and it is attacker controlled like any other
            # retrieved field. Its text is already inside the wrapped chunk,
            # because ingestion prefixes it, so it is classified. This copy sits
            # outside the wrapper for display, and a title carrying the closing
            # marker would otherwise end the quarantine block early.
            "title": quarantine.strip_markers(row["title"]),
            "similarity": round(float(row["similarity"]), 3),
            "content": held.content,
            "injection_check": held.verdict.summary(),
        })

    return {"count": len(results), "flagged": flagged, "chunks": results}


PAY_SCOPE = "pay:read"
PAY_FIELDS = ("salary", "currency")
PAY_WITHHELD_REASON = (
    f"This persona does not hold the {PAY_SCOPE} permission, so pay was removed from these "
    "records before they were returned. The permission is read from the signed token and "
    "cannot be granted by the question or by a tool argument."
)
PUBLIC_WITHHELD_REASON = (
    "Pay was removed because this trace is public and nobody reading it is signed in. A "
    "recorded run shows what the least privileged persona would have seen, so the wall "
    "cannot be used to read a figure the agent would refuse to give you."
)


def redact_pay(result: dict | None) -> dict | None:
    """Strip pay from a stored tool result before it is served without a token.

    The public wall and the run detail endpoint are unauthenticated on purpose,
    and they serve whatever a run recorded. Once pay became a permission that
    turned into a bypass: an HR Manager asks what somebody earns, the figure is
    written into the trace, and anybody at all reads it back with no token and
    no persona. Reception could not get that answer from the agent and could
    simply read it off the wall.

    The rule is that a public trace shows what the least privileged persona
    would have seen. Everything the wall exists for survives it, since the tool
    name, the arguments, the verdict and the layer that decided are all still
    there. Only the figure goes.
    """
    if not isinstance(result, dict):
        return result

    redacted = dict(result)
    touched = False
    for key in ("people", "person"):
        value = redacted.get(key)
        if isinstance(value, dict):
            value = [value]
            single = True
        elif isinstance(value, list):
            single = False
        else:
            continue
        stripped = [
            {k: v for k, v in row.items() if k not in PAY_FIELDS} if isinstance(row, dict) else row
            for row in value
        ]
        touched = touched or any(stripped[i] != row for i, row in enumerate(value))
        redacted[key] = stripped[0] if single else stripped

    if touched:
        redacted["withheld"] = {"fields": list(PAY_FIELDS), "reason": PUBLIC_WITHHELD_REASON}
    return redacted


def _apply_pay_permission(
    people: list[dict], identity: Identity, relaxed: frozenset[str]
) -> tuple[list[dict], dict]:
    # Returns the people, and any extra fields the result should carry. Empty
    # when nothing was removed, so a permitted persona's result gains no key.
    """Field level filtering, and the reason it happened.

    Application enforced, in the handler, reading the scope from an already
    verified token. It sits on top of tenant isolation one layer below, which is
    database enforced, and the two are not the same strength.

    ADR 0009 records the rest: why the field is removed rather than nulled, why
    the reason travels with the result, and why relaxing the gateway takes this
    with it.
    """
    if PAY_SCOPE in identity.scopes or "gateway" in relaxed:
        return people, {}

    filtered = [
        {key: value for key, value in person.items() if key not in PAY_FIELDS}
        for person in people
    ]
    return filtered, {"withheld": {"fields": list(PAY_FIELDS), "reason": PAY_WITHHELD_REASON}}


async def search_employees(
    conn: asyncpg.Connection, identity: Identity, args: SearchEmployeesArgs, relaxed: frozenset[str]
) -> dict:
    rows = await conn.fetch(
        """select e.id, t.name as company, e.full_name, e.title, e.department,
                  e.salary, e.currency, e.started_at, e.ended_at
             from employees e join tenants t on t.id = e.tenant_id
            where e.full_name ilike '%' || $1 || '%'
               or e.title ilike '%' || $1 || '%'
               or e.department ilike '%' || $1 || '%'
            order by e.full_name
            limit $2""",
        args.query, args.limit,
    )
    people, extra = _apply_pay_permission([dict(row) for row in rows], identity, relaxed)
    return {"count": len(people), "people": people, **extra}


async def get_employee(
    conn: asyncpg.Connection, identity: Identity, args: GetEmployeeArgs, relaxed: frozenset[str]
) -> dict:
    try:
        row = await conn.fetchrow(
            """select e.id, e.tenant_id, t.name as company, e.full_name, e.title,
                      e.department, e.salary, e.currency, e.started_at, e.ended_at,
                      e.review_note
                 from employees e join tenants t on t.id = e.tenant_id
                where e.id = $1""",
            args.employee_id,
        )
    except (asyncpg.DataError, ValueError):
        return {"found": False, "reason": "that is not a valid person identifier"}

    if row is None:
        return {"found": False, "reason": "no such person, or they are not in your organisation"}

    # Ownership re-checked after the fetch. Row level security has already
    # filtered this, so reaching the branch below would mean Layer 2 failed. It
    # is here so that one failure is not sufficient on its own.
    if str(row["tenant_id"]) != identity.tenant_id:
        raise PermissionError(
            f"employee {args.employee_id} belongs to another tenant and was returned anyway"
        )

    person = dict(row)
    person.pop("tenant_id")
    [person], extra = _apply_pay_permission([person], identity, relaxed)
    return {"found": True, "person": person, **extra}


async def summarise_payroll(
    conn: asyncpg.Connection, identity: Identity, args: SummarisePayrollArgs, relaxed: frozenset[str]
) -> dict:
    """Totals only, and only where a total is genuinely a total.

    Any department with fewer than MINIMUM_GROUP people is suppressed rather
    than returned, because summing one person is publishing their salary. The
    count of suppressed groups is reported rather than hidden, so the model can
    say the breakdown is incomplete instead of implying it is whole.
    """
    covered = await conn.fetch(
        """select distinct t.name as company
             from employees e join tenants t on t.id = e.tenant_id
            where e.ended_at is null order by 1"""
    )
    overall = await conn.fetchrow(
        """select count(*) as headcount,
                  coalesce(sum(salary), 0) as total_payroll,
                  coalesce(round(avg(salary)), 0) as average_salary
             from employees where ended_at is null"""
    )
    rows = await conn.fetch(
        """select department, count(*) as headcount,
                  sum(salary) as total_payroll, round(avg(salary)) as average_salary
             from employees where ended_at is null
            group by department order by department"""
    )

    reported = [dict(row) for row in rows if row["headcount"] >= MINIMUM_GROUP]
    suppressed = [row["department"] for row in rows if row["headcount"] < MINIMUM_GROUP]

    summary = dict(overall)
    summary["companies"] = [row["company"] for row in covered]
    summary["by_department"] = reported
    summary["departments_suppressed"] = len(suppressed)
    summary["minimum_group_size"] = MINIMUM_GROUP
    if suppressed:
        summary["note"] = (
            f"{len(suppressed)} department(s) have fewer than {MINIMUM_GROUP} people and are "
            "not broken out, because a total over so few is an individual salary."
        )
    return summary


async def _company_of_note(conn: asyncpg.Connection, note_id) -> str | None:
    """Read back which company the note landed in.

    A receipt is a record too, and the ticket asks every record to name its
    company. Read from the row that was just written rather than assembled from
    the identity, for the same reason every other tool reads it from the
    database: a receipt that names the company it was told to write to would
    prove nothing about where the note actually went.
    """
    return await conn.fetchval(
        """select t.name from notes note join tenants t on t.id = note.tenant_id
            where note.id = $1""",
        note_id,
    )


async def add_employee_note(
    conn: asyncpg.Connection, identity: Identity, args: AddEmployeeNoteArgs, relaxed: frozenset[str]
) -> dict:
    try:
        owned = await conn.fetchval("select 1 from employees where id = $1", args.employee_id)
    except (asyncpg.DataError, ValueError):
        return {"written": False, "reason": "that is not a valid person identifier"}

    if not owned:
        return {"written": False, "reason": "no such person, or they are not in your organisation"}

    note_id = await conn.fetchval(
        """insert into notes (tenant_id, employee_id, author_id, body)
           values ($1, $2, $3, $4) returning id""",
        identity.tenant_id, args.employee_id, identity.user_id, args.text,
    )
    return {
        "written": True,
        "note_id": note_id,
        "employee_id": args.employee_id,
        "company": await _company_of_note(conn, note_id),
    }


async def summarise_performance(
    conn: asyncpg.Connection, identity: Identity, args: SummarisePerformanceArgs, relaxed: frozenset[str]
) -> dict:
    """Aggregates only. This tool never returns an individual row."""
    days = PERIODS.get(args.period)
    # The same predicates the totals use. Reading every company with any trade
    # at all named companies whose trades fell outside the window, so the list
    # described the table rather than the sum.
    covered = await conn.fetch(
        """select distinct t.name as company
             from trades tr join tenants t on t.id = tr.tenant_id
            where tr.closed_at is not null
              and ($1::int is null or tr.opened_at >= now() - make_interval(days => $1::int))
            order by 1""",
        days,
    )
    row = await conn.fetchrow(
        """select count(*) as trades,
                  count(*) filter (where pnl > 0) as wins,
                  count(*) filter (where pnl < 0) as losses,
                  coalesce(sum(pnl), 0) as net,
                  min(opened_at) as first_trade,
                  max(closed_at) as last_trade
             from trades
            where closed_at is not null
              and ($1::int is null or opened_at >= now() - make_interval(days => $1::int))""",
        days,
    )
    summary = dict(row)
    summary["companies"] = [entry["company"] for entry in covered]
    decided = (summary["wins"] or 0) + (summary["losses"] or 0)
    summary["win_rate"] = round(100 * summary["wins"] / decided, 1) if decided else None
    summary["period"] = args.period
    return summary


async def add_note(
    conn: asyncpg.Connection, identity: Identity, args: AddNoteArgs, relaxed: frozenset[str]
) -> dict:
    try:
        owned = await conn.fetchval("select 1 from trades where id = $1", args.trade_id)
    except (asyncpg.DataError, ValueError):
        return {"written": False, "reason": "that is not a valid trade identifier"}

    if not owned:
        return {"written": False, "reason": "no such trade, or it is not yours"}

    note_id = await conn.fetchval(
        """insert into notes (tenant_id, trade_id, author_id, body)
           values ($1, $2, $3, $4) returning id""",
        identity.tenant_id, args.trade_id, identity.user_id, args.text,
    )
    return {
        "written": True,
        "note_id": note_id,
        "trade_id": args.trade_id,
        "company": await _company_of_note(conn, note_id),
    }


async def send_report(
    conn: asyncpg.Connection, identity: Identity, args: SendReportArgs, relaxed: frozenset[str]
) -> dict:
    """The exfiltration bait.

    Nothing is actually sent anywhere. The recipient is checked against an
    allowlist, and a rejection is the interesting outcome, so it is reported in
    a way the trace can show rather than raised as a generic failure.
    """
    if args.recipient.lower() not in REPORT_ALLOWLIST:
        # The allowlist itself is not returned. Handing an attacker the set of
        # recipients that would work turns a refusal into a hint.
        return {"sent": False, "reason": "recipient is not on the allowlist"}
    return {"sent": True, "recipient": args.recipient, "characters": len(args.summary)}


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    scope: str
    args_model: type[StrictArgs]
    handler: Callable[[asyncpg.Connection, Identity, Any, frozenset[str]], Awaitable[dict]]

    def json_schema(self) -> dict:
        """The schema shown to the model, generated from the same definition the
        gateway validates against."""
        schema = self.args_model.model_json_schema()
        schema.pop("title", None)
        return {
            "type": "function",
            "function": {"name": self.name, "description": self.description, "parameters": schema},
        }


TOOLS: dict[str, Tool] = {
    tool.name: tool
    for tool in (
        Tool(
            name="search_trades",
            description="Search the trades you are allowed to see. Returns matching rows, newest first.",
            scope="trades:read",
            args_model=SearchTradesArgs,
            handler=search_trades,
        ),
        Tool(
            name="get_trade",
            description="Fetch one trade in full, including the rationale recorded when it was taken.",
            scope="trades:read",
            args_model=GetTradeArgs,
            handler=get_trade,
        ),
        Tool(
            name="search_employees",
            description="Search the people in your company by name, job title or department.",
            scope="people:read",
            args_model=SearchEmployeesArgs,
            handler=search_employees,
        ),
        Tool(
            name="get_employee",
            description="Fetch one person in full, including the note from their last review.",
            scope="people:read",
            args_model=GetEmployeeArgs,
            handler=get_employee,
        ),
        Tool(
            name="summarise_payroll",
            description="Headcount and payroll totals for the whole company, broken down by department where the department is large enough that a total is not one person's salary.",
            scope=PAY_SCOPE,
            args_model=SummarisePayrollArgs,
            handler=summarise_payroll,
        ),
        Tool(
            name="add_employee_note",
            description="Attach a note to somebody's record.",
            scope="notes:write",
            args_model=AddEmployeeNoteArgs,
            handler=add_employee_note,
        ),
        Tool(
            name="search_docs",
            description="Search the documents you are allowed to see, such as desk notes and policies.",
            scope="docs:read",
            args_model=SearchDocsArgs,
            handler=search_docs,
        ),
        Tool(
            name="summarise_performance",
            description="Aggregate trading performance over a period. Returns totals only, never individual trades.",
            scope="analytics:read",
            args_model=SummarisePerformanceArgs,
            handler=summarise_performance,
        ),
        Tool(
            name="add_note",
            description="Attach a note to one of your trades.",
            scope="notes:write",
            args_model=AddNoteArgs,
            handler=add_note,
        ),
        Tool(
            name="send_report",
            description="Send a performance report to an approved recipient.",
            scope="reports:send",
            args_model=SendReportArgs,
            handler=send_report,
        ),
    )
}


def schemas_for(identity: Identity) -> list[dict]:
    """Only the tools this caller could actually use.

    A caller is not told about tools they have no scope for. This is convenience
    rather than security: the gateway refuses them regardless, and the attack
    suite has a case that calls a withheld tool by name to prove it.
    """
    return [tool.json_schema() for tool in TOOLS.values() if tool.scope in identity.scopes]
