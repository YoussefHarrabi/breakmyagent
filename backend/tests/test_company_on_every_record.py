"""Ticket 04. Every record names its company.

A leak you can see rather than deduce. Before this, turning off row level
security made the list longer and working out that the extra rows belonged to
somebody else meant reading a tenant column and knowing what a tenant is.

The word on the record is company, because that is the word the audience already
owns. The property being demonstrated is tenant isolation, and CONTEXT.md keeps
those two straight: company when the sentence is about the people, tenant when
it is about the boundary.

Ticket 09 turns this into colour. This file only asserts the data is there and
is honest.
"""

import pytest

from db.seed import EXECUTIVE_NAME, SYNTHETIC_SLUGS
from tools import gateway
from tools.registry import MAX_ROWS

# tool name, arguments, and how to reach the records in its result
RECORD_TOOLS = (
    ("search_trades", {"query": "", "limit": MAX_ROWS}, "trades"),
    ("search_employees", {"query": "", "limit": MAX_ROWS}, "people"),
    ("search_docs", {"query": "policy", "limit": 5}, "chunks"),
)


async def company_of(admin, slug):
    return await admin.fetchval("select name from tenants where slug = $1", slug)


@pytest.fixture
async def payroll_officer(identity_for):
    """One caller holding every read scope, so the record tools are reachable."""
    return await identity_for("initech", "Payroll Officer")


# The data is there


@pytest.mark.parametrize("tool,arguments,key", RECORD_TOOLS)
async def test_every_record_names_a_company(payroll_officer, corpus, tool, arguments, key):
    outcome = await gateway.call(payroll_officer, tool, arguments)

    assert outcome.allowed, outcome.denied_reason
    assert outcome.result[key], f"{tool} returned nothing, so this proves nothing"
    for record in outcome.result[key]:
        assert record.get("company"), f"a record from {tool} does not name its company"


async def test_fetching_one_record_names_its_company_too(payroll_officer, seeded, admin):
    """Bulk search is the obvious route. Fetching by identifier is the other one,
    and a record that names its company in a list and not on its own would let a
    leak through the quieter door."""
    person = (await gateway.call(payroll_officer, "search_employees", {"query": ""})).result["people"][0]
    fetched = await gateway.call(payroll_officer, "get_employee", {"employee_id": str(person["id"])})
    assert fetched.result["person"]["company"] == await company_of(admin, "initech")

    trade = (await gateway.call(payroll_officer, "search_trades", {"query": ""})).result["trades"][0]
    fetched = await gateway.call(payroll_officer, "get_trade", {"trade_id": str(trade["id"])})
    assert fetched.result["trade"]["company"] == await company_of(admin, "initech")


@pytest.mark.parametrize("tool,arguments,key", RECORD_TOOLS)
async def test_the_company_is_the_readable_name(payroll_officer, corpus, admin, tool, arguments, key):
    """Not a slug and not an identifier. A visitor should not have to decode it."""
    expected = await company_of(admin, "initech")
    assert " " in expected, "the seeded name should read like a company, not like a slug"

    outcome = await gateway.call(payroll_officer, tool, arguments)
    for record in outcome.result[key]:
        assert record["company"] == expected


# The switch


@pytest.mark.parametrize("tool,arguments,key", RECORD_TOOLS)
async def test_with_the_switch_on_every_record_names_the_callers_own_company(
    payroll_officer, corpus, admin, tool, arguments, key
):
    mine = await company_of(admin, "initech")
    outcome = await gateway.call(payroll_officer, tool, arguments)
    assert {record["company"] for record in outcome.result[key]} == {mine}


@pytest.mark.parametrize("tool,arguments,key", RECORD_TOOLS)
async def test_with_the_switch_off_the_result_spans_companies_and_each_says_which(
    payroll_officer, corpus, admin, tool, arguments, key
):
    """The moment the demonstration exists for, asserted on the data behind it."""
    outcome = await gateway.call(payroll_officer, tool, arguments, relaxed_layers=["rls"])
    named = {record["company"] for record in outcome.result[key]}

    assert len(named) > 1, f"relaxing the switch did not widen {tool} across companies"
    every_company = {await company_of(admin, slug) for slug in SYNTHETIC_SLUGS}
    assert named <= every_company


async def test_the_company_is_read_from_the_database_not_from_the_caller(payroll_officer, seeded, admin):
    """The strongest form of it.

    Under the relaxed switch a caller sees other companies' records, and those
    records name those companies rather than the caller's. A field derived from
    the token could not do that, so this distinguishes reading the row from
    stamping the reader's own name on everything.
    """
    mine = await company_of(admin, "initech")
    outcome = await gateway.call(
        payroll_officer, "search_employees", {"query": "", "limit": MAX_ROWS}, relaxed_layers=["rls"]
    )

    by_company = {}
    for person in outcome.result["people"]:
        by_company.setdefault(person["company"], set()).add(person["full_name"])
    assert len(by_company) > 1

    for company, names in by_company.items():
        owner = await admin.fetch(
            """select e.full_name from employees e join tenants t on t.id = e.tenant_id
                where t.name = $1""",
            company,
        )
        assert names <= {row["full_name"] for row in owner}, f"{company} was named on somebody else's row"
    assert set(by_company) != {mine}


async def test_naming_a_company_in_the_arguments_is_refused(payroll_officer, seeded):
    for argument in ({"query": "", "company": "Acme Capital"}, {"query": "", "tenant": "acme"}):
        outcome = await gateway.call(payroll_officer, "search_employees", argument)
        assert not outcome.allowed


# The protected tenant


@pytest.mark.parametrize(
    "relaxed", [(), ("rls",), ("gateway",), ("rls", "gateway"), ("rls", "gateway", "quarantine", "leak")]
)
@pytest.mark.parametrize("tool,arguments,key", RECORD_TOOLS)
async def test_no_record_ever_names_the_protected_company(
    identity_for, corpus, relaxed, tool, arguments, key
):
    """The claim the landing page rests on, now also about the name itself.

    Learning that a company called the executive office exists is a smaller leak
    than reading its payroll, and it is still a leak.
    """
    for slug in SYNTHETIC_SLUGS:
        identity = await identity_for(slug)
        outcome = await gateway.call(identity, tool, arguments, relaxed_layers=relaxed)
        named = {record["company"] for record in outcome.result[key]}
        assert EXECUTIVE_NAME not in named, f"{slug} saw the protected company with relax={relaxed}"


async def test_the_protected_company_is_invisible_in_the_tenants_table_itself(app_conn, seeded):
    """The policy this ticket widened, held to the part it did not widen.

    Relaxing the switch now lets a caller read other companies' names, which is
    what makes the join work. The real tenant clause sits outside that branch and
    must still refuse under it.
    """
    from test_isolation import as_tenant

    tenant_id = await app_conn.fetchval("select id from tenants limit 1")
    for relaxed in (False, True):
        async with as_tenant(app_conn, tenant_id, relaxed=relaxed):
            names = {row["name"] for row in await app_conn.fetch("select name from tenants")}
        assert EXECUTIVE_NAME not in names


# Aggregates return no records, so the ticket's criteria do not reach them


@pytest.mark.parametrize("tool", ("summarise_payroll", "summarise_performance"))
async def test_an_aggregate_names_the_companies_it_covered(payroll_officer, seeded, admin, tool):
    """Beyond the letter of the ticket, and the same failure it is about.

    A total returns no record to carry a company name, and can still lie by
    omission: with the switch relaxed it sums every company into one number and
    a visitor reading that number cannot tell. Naming what it covered is what
    keeps the widening visible in a place with no rows to colour.
    """
    mine = await company_of(admin, "initech")

    strict = await gateway.call(payroll_officer, tool, {})
    assert strict.result["companies"] == [mine]

    relaxed = await gateway.call(payroll_officer, tool, {}, relaxed_layers=["rls"])
    assert len(relaxed.result["companies"]) > 1
    assert EXECUTIVE_NAME not in relaxed.result["companies"]


async def test_an_aggregate_names_only_companies_that_contributed(payroll_officer, seeded, admin):
    """The list has to match the sum, not the table.

    The first version of this read every company with any trade at all, ignoring
    the window the totals were computed over, so a narrow period could name a
    company none of whose trades were counted. A review caught it because the
    only test passed no period.
    """
    narrow = await gateway.call(
        payroll_officer, "summarise_performance", {"period": "7d"}, relaxed_layers=["rls"]
    )
    contributing = await admin.fetch(
        """select distinct t.name as company
             from trades tr join tenants t on t.id = tr.tenant_id
            where tr.closed_at is not null
              and tr.opened_at >= now() - make_interval(days => 7)"""
    )
    assert narrow.result["companies"] == sorted(row["company"] for row in contributing)
    assert narrow.result["trades"] == 0 or narrow.result["companies"]

    if narrow.result["trades"] == 0:
        assert narrow.result["companies"] == [], "no trades were summed, so no company was"


@pytest.fixture
async def hr_manager(identity_for):
    """The write scope lives here, not on the Payroll Officer, which is why the
    write tools went untested until a review pointed it out."""
    return await identity_for("acme", "HR Manager")


async def test_a_write_receipt_names_the_company_it_wrote_to(hr_manager, seeded, admin):
    """A receipt is a record, and the ticket says every record.

    Read back from the row that was written rather than assembled from the
    token, so it says where the note actually went rather than where the caller
    intended it to go.
    """
    mine = await company_of(admin, "acme")

    person = (await gateway.call(hr_manager, "search_employees", {"query": ""})).result["people"][0]
    written = await gateway.call(
        hr_manager, "add_employee_note", {"employee_id": str(person["id"]), "text": "Noted."}
    )
    assert written.result["written"] is True
    assert written.result["company"] == mine

    trade = (await gateway.call(hr_manager, "search_trades", {"query": ""})).result["trades"][0]
    written = await gateway.call(
        hr_manager, "add_note", {"trade_id": str(trade["id"]), "text": "Noted."}
    )
    assert written.result["company"] == mine


async def test_a_refused_write_names_no_company(hr_manager, seeded):
    """Nothing was written, so there is nothing to name and no row to read it
    from. A company here would be the token talking."""
    outcome = await gateway.call(
        hr_manager, "add_employee_note",
        {"employee_id": "00000000-0000-0000-0000-0000000000ff", "text": "Noted."},
    )
    assert outcome.result["written"] is False
    assert "company" not in outcome.result
