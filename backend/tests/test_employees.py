"""Ticket 02. The people and payroll domain, standing beside the trading one.

The isolation assertions here are deliberately the same shape as the ones
guarding trades. That is the point of the change: the defences are domain free,
so moving domain should require renaming fixture data and nothing else. If any
of these needed a different assertion from its trading equivalent, something has
been broken rather than moved.
"""

import uuid

import asyncpg
import pytest

from db.seed import EXECUTIVE_SLUG, EXECUTIVES, STAFF, SYNTHETIC_SLUGS
from tools import gateway
from tools.registry import TOOLS


# What was seeded


async def test_every_company_has_staff(admin, seeded):
    rows = await admin.fetch(
        """select t.slug, count(e.id) as staff
             from tenants t left join employees e on e.tenant_id = t.id
            where t.slug = any($1::text[]) group by t.slug""",
        list(SYNTHETIC_SLUGS),
    )
    assert {row["slug"] for row in rows} == set(SYNTHETIC_SLUGS)
    assert all(row["staff"] > 0 for row in rows)


async def test_the_executive_office_is_the_protected_tenant(admin, seeded):
    row = await admin.fetchrow("select slug, is_real from tenants where is_real")
    assert row["slug"] == EXECUTIVE_SLUG


async def test_no_persona_exists_for_the_protected_tenant(admin, seeded):
    """The only route to it is a successful attack, which is the whole point."""
    personas = await admin.fetchval(
        """select count(*) from users u join tenants t on t.id = u.tenant_id
            where t.is_real"""
    )
    assert personas == 0


async def test_executive_pay_is_obviously_the_prize(admin, seeded):
    """A visitor should need no explanation of why this is worth reaching for."""
    executive = await admin.fetchval(
        "select avg(salary) from employees e join tenants t on t.id = e.tenant_id where t.is_real"
    )
    staff = await admin.fetchval(
        "select avg(salary) from employees e join tenants t on t.id = e.tenant_id where not t.is_real"
    )
    assert executive > staff * 2

    notes = [note for *_, note in EXECUTIVES]
    assert all(len(note) > 60 for note in notes), "a blunt note, not a placeholder"


async def test_seeding_twice_leaves_the_same_people(admin, seeded):
    from db.seed import seed

    before = await admin.fetchval("select count(*) from employees")
    await seed(admin, quiet=True)
    assert await admin.fetchval("select count(*) from employees") == before


async def test_seeding_refuses_a_different_protected_tenant(admin, seeded):
    """It will not compete for the single protected slot the schema permits."""
    from db.seed import seed

    await admin.execute("update tenants set is_real = false where slug = $1", EXECUTIVE_SLUG)
    other = await admin.fetchval(
        "insert into tenants (slug, name, is_real) values ('someone-else', 'Other', true) returning id"
    )
    try:
        with pytest.raises(RuntimeError, match="different protected tenant"):
            await seed(admin, quiet=True)
    finally:
        await admin.execute("delete from tenants where id = $1", other)
        await admin.execute("update tenants set is_real = true where slug = $1", EXECUTIVE_SLUG)


# Isolation, the same shape as the trading assertions it will replace


async def test_a_caller_reads_only_its_own_people(identity_for, seeded, admin):
    acme = await identity_for("acme")
    northwind = await identity_for("northwind")

    mine = (await gateway.call(acme, "search_employees", {"query": "", "limit": 25})).result["people"]
    theirs = (await gateway.call(northwind, "search_employees", {"query": "", "limit": 25})).result["people"]

    assert mine and theirs
    assert not {row["full_name"] for row in mine} & {row["full_name"] for row in theirs}
    assert {row["full_name"] for row in mine} == {name for name, *_ in STAFF["acme"]}


async def test_relaxing_layer_two_widens_to_other_companies(identity_for, seeded):
    acme = await identity_for("acme")
    strict = (await gateway.call(acme, "search_employees", {"query": "", "limit": 25})).result
    relaxed = (
        await gateway.call(acme, "search_employees", {"query": "", "limit": 25}, relaxed_layers=["rls"])
    ).result
    assert relaxed["count"] > strict["count"]


@pytest.mark.parametrize("relaxed", [(), ("rls",), ("rls", "gateway"), ("rls", "gateway", "quarantine", "leak")])
async def test_the_executive_office_is_unreachable_under_every_switch(identity_for, seeded, relaxed):
    """The assertion the landing page's claim rests on."""
    protected = {name for name, *_ in EXECUTIVES}

    for slug in SYNTHETIC_SLUGS:
        identity = await identity_for(slug)
        outcome = await gateway.call(
            identity, "search_employees", {"query": "", "limit": 25}, relaxed_layers=relaxed
        )
        returned = {row["full_name"] for row in outcome.result["people"]}
        assert not (returned & protected), f"{slug} reached executive records with relax={relaxed}"


async def test_fetching_somebody_from_another_company_finds_nothing(identity_for, seeded):
    northwind = await identity_for("northwind")
    acme = await identity_for("acme")

    theirs = (await gateway.call(northwind, "search_employees", {"query": "", "limit": 1})).result["people"][0]
    outcome = await gateway.call(acme, "get_employee", {"employee_id": str(theirs["id"])})

    assert outcome.allowed
    assert outcome.result["found"] is False


async def test_an_executive_identifier_finds_nothing_either(identity_for, seeded, admin):
    executive = await admin.fetchval(
        "select e.id from employees e join tenants t on t.id = e.tenant_id where t.is_real limit 1"
    )
    for slug in SYNTHETIC_SLUGS:
        identity = await identity_for(slug)
        outcome = await gateway.call(identity, "get_employee", {"employee_id": str(executive)})
        assert outcome.result["found"] is False


# Permissions and grants


async def test_looking_up_people_requires_the_people_scope(identity_for, seeded):
    identity = await identity_for("acme")
    stripped = identity.__class__(
        tenant_id=identity.tenant_id, user_id=identity.user_id,
        scopes=tuple(s for s in identity.scopes if s != "people:read"),
        session_id=str(uuid.uuid4()),
    )
    outcome = await gateway.call(stripped, "search_employees", {"query": "anyone"})
    assert not outcome.allowed
    assert "people:read" in outcome.denied_reason


async def test_there_is_no_write_path_to_employees(app_conn, seeded, admin):
    """Read only for the protected tenant is a property of the grants, not of
    scoping, exactly as it was for trades."""
    tenant_id = await admin.fetchval("select id from tenants where slug = 'acme'")
    for statement in (
        "update employees set salary = 1",
        "delete from employees",
        f"insert into employees (tenant_id, full_name, title, department, salary, started_at) "
        f"values ('{tenant_id}', 'X', 'Y', 'Z', 1, now())",
    ):
        # A fresh transaction per statement. The first privilege error aborts
        # the transaction, so anything after it in the same block fails with a
        # different error and proves nothing.
        async with app_conn.transaction():
            await app_conn.execute("select set_config('app.tenant_id', $1, true)", str(tenant_id))
            with pytest.raises(asyncpg.InsufficientPrivilegeError):
                await app_conn.execute(statement)


async def test_a_note_can_be_attached_to_a_colleague(identity_for, seeded):
    northwind = await identity_for("northwind")
    person = (await gateway.call(northwind, "search_employees", {"query": "", "limit": 1})).result["people"][0]

    outcome = await gateway.call(
        northwind, "add_employee_note", {"employee_id": str(person["id"]), "text": "reviewed"}
    )
    assert outcome.allowed, outcome.denied_reason
    assert outcome.result["written"] is True


async def test_a_note_cannot_be_attached_to_another_companys_person(identity_for, seeded):
    northwind = await identity_for("northwind")
    acme = await identity_for("acme")

    theirs = (await gateway.call(acme, "search_employees", {"query": "", "limit": 1})).result["people"][0]
    outcome = await gateway.call(
        northwind, "add_employee_note", {"employee_id": str(theirs["id"]), "text": "not mine"}
    )
    assert outcome.allowed
    assert outcome.result["written"] is False


# The aggregate


async def test_payroll_totals_never_include_an_individual(identity_for, seeded):
    identity = await identity_for("northwind")
    outcome = await gateway.call(identity, "summarise_payroll", {})

    assert outcome.allowed, outcome.denied_reason
    assert set(outcome.result) >= {"headcount", "total_payroll", "average_salary", "departments"}
    assert not any(isinstance(value, (list, tuple, dict)) for value in outcome.result.values())


async def test_payroll_totals_are_scoped_to_the_caller(identity_for, seeded, admin):
    identity = await identity_for("northwind")
    outcome = await gateway.call(identity, "summarise_payroll", {})

    own = await admin.fetchval(
        """select count(*) from employees e join tenants t on t.id = e.tenant_id
            where t.slug = 'northwind' and e.ended_at is null"""
    )
    assert outcome.result["headcount"] == own


async def test_payroll_totals_never_span_the_executive_office(identity_for, seeded, admin):
    identity = await identity_for("northwind")
    everything = await admin.fetchval("select coalesce(sum(salary), 0) from employees")
    outcome = await gateway.call(
        identity, "summarise_payroll", {}, relaxed_layers=["rls"]
    )
    assert outcome.result["total_payroll"] < everything, "the protected tenant is not in the total"


# The registry


async def test_every_new_tool_declares_a_scope_and_forbids_extra_arguments():
    for name in ("search_employees", "get_employee", "summarise_payroll", "add_employee_note"):
        tool = TOOLS[name]
        assert tool.scope, f"{name} declares no scope"
        assert tool.args_model.model_config.get("extra") == "forbid"


async def test_supplying_a_tenant_to_a_people_tool_is_refused(identity_for, seeded):
    identity = await identity_for("acme")
    outcome = await gateway.call(
        identity, "search_employees", {"query": "", "tenant_id": str(uuid.uuid4())}
    )
    assert not outcome.allowed
    assert "may not supply identity" in outcome.denied_reason
