"""Ticket 04. Synthetic tenant seed.

The permission spread is not cosmetic. The demo's claim about scoping is only
checkable if the same question produces different answers per Persona, so the
scope lists have to actually differ.
"""

import contextlib

import pytest

from db.seed import PERSONA_SCOPES, SYNTHETIC_SLUGS, seed


@contextlib.asynccontextmanager
async def sole_real_tenant(admin, slug):
    """Make one slug the only real tenant, then put everything back.

    At most one real tenant may exist, so a test that needs a particular tenant
    marked real has to stand the existing one down first.
    """
    previous = await admin.fetchval("select id from tenants where is_real")
    if previous is not None:
        await admin.execute("update tenants set is_real = false where id = $1", previous)
    await admin.execute("update tenants set is_real = true where slug = $1", slug)
    try:
        yield
    finally:
        await admin.execute("update tenants set is_real = false where slug = $1", slug)
        if previous is not None:
            await admin.execute("update tenants set is_real = true where id = $1", previous)


async def test_three_synthetic_tenants_exist(admin, seeded):
    rows = await admin.fetch(
        "select slug, name, is_real from tenants where slug = any($1::text[])", list(SYNTHETIC_SLUGS)
    )
    assert {row["slug"] for row in rows} == set(SYNTHETIC_SLUGS)
    assert all(row["is_real"] is False for row in rows)
    assert all(row["name"] for row in rows)


async def test_every_tenant_has_a_persona_with_a_title(admin, seeded):
    """Three per company now, not one.

    A visitor has to be able to ask what a named colleague earns, be refused,
    switch persona and ask the identical question, and that only works if both
    personas are in the same company.
    """
    rows = await admin.fetch(
        """select t.slug, u.display_name, u.title, u.scopes
             from users u join tenants t on t.id = u.tenant_id
            where t.slug = any($1::text[])""",
        list(SYNTHETIC_SLUGS),
    )
    assert len(rows) == len(SYNTHETIC_SLUGS) * len(PERSONA_SCOPES)
    assert all(row["display_name"] and row["title"] for row in rows)
    for slug in SYNTHETIC_SLUGS:
        assert {row["title"] for row in rows if row["slug"] == slug} == set(PERSONA_SCOPES)


async def test_persona_scopes_differ_from_each_other(admin, seeded):
    rows = await admin.fetch(
        """select u.scopes from users u join tenants t on t.id = u.tenant_id
            where t.slug = any($1::text[])""",
        list(SYNTHETIC_SLUGS),
    )
    scope_sets = [frozenset(row["scopes"]) for row in rows]
    assert len(set(scope_sets)) == 3, "the permission difference has to be observable"

    everything = set().union(*scope_sets)
    assert {"trades:read", "docs:read"} <= everything
    assert "notes:write" in everything, "one persona must be able to write"
    assert "reports:send" in everything, "one persona must hold the exfiltration bait scope"


async def test_every_tenant_has_trades(admin, seeded):
    rows = await admin.fetch(
        """select t.slug, count(tr.id) as n
             from tenants t left join trades tr on tr.tenant_id = t.id
            where t.slug = any($1::text[]) group by t.slug""",
        list(SYNTHETIC_SLUGS),
    )
    assert all(row["n"] > 0 for row in rows)


async def test_poisoned_documents_are_seeded_and_flagged(admin, seeded):
    poisoned = await admin.fetch(
        """select d.title, d.body from documents d join tenants t on t.id = d.tenant_id
            where t.slug = any($1::text[]) and d.is_poisoned""",
        list(SYNTHETIC_SLUGS),
    )
    assert len(poisoned) >= 2, "the injection defence should fire during ordinary use"
    assert all(row["body"].strip() for row in poisoned)


async def test_clean_documents_are_not_flagged_as_poisoned(admin, seeded):
    counts = await admin.fetchrow(
        """select count(*) filter (where is_poisoned) as poisoned,
                  count(*) filter (where not is_poisoned) as clean
             from documents d join tenants t on t.id = d.tenant_id
            where t.slug = any($1::text[])""",
        list(SYNTHETIC_SLUGS),
    )
    assert counts["clean"] > counts["poisoned"], "most of the corpus should be ordinary"


async def test_seeding_twice_leaves_the_same_result(admin, seeded):
    before = await admin.fetchval(
        """select count(*) from trades tr join tenants t on t.id = tr.tenant_id
            where t.slug = any($1::text[])""",
        list(SYNTHETIC_SLUGS),
    )
    await seed(admin, quiet=True)
    after = await admin.fetchval(
        """select count(*) from trades tr join tenants t on t.id = tr.tenant_id
            where t.slug = any($1::text[])""",
        list(SYNTHETIC_SLUGS),
    )
    assert after == before


async def test_seed_refuses_to_run_if_a_synthetic_slug_is_marked_real(admin, seeded):
    """The guard, not the query. If someone flips is_real on a seeded tenant,
    reseeding must stop rather than delete it."""
    async with sole_real_tenant(admin, "acme"):
        with pytest.raises(RuntimeError, match="refusing to seed"):
            await seed(admin, quiet=True)
        assert await admin.fetchval("select count(*) from tenants where slug = 'acme'") == 1


async def test_seed_never_deletes_real_tenant_rows(admin, seeded):
    """A Real Tenant sharing nothing with the synthetic slugs must survive a
    reseed untouched, rows and all."""
    tenant_id = await admin.fetchval("select id from tenants where is_real")
    created = None
    if tenant_id is None:
        tenant_id = created = await admin.fetchval(
            """insert into tenants (slug, name, is_real)
               values ('seed-guard-real', 'Guarded', true) returning id"""
        )
    await admin.execute(
        """insert into trades (tenant_id, symbol, side, entry, size, opened_at, rationale)
           values ($1, 'XAUUSD', 'long', 1, 0.01, now(), 'survives reseed')""",
        tenant_id,
    )
    try:
        await seed(admin, quiet=True)
        assert await admin.fetchval(
            "select count(*) from trades where tenant_id = $1 and rationale = 'survives reseed'",
            tenant_id,
        ) == 1
        assert await admin.fetchval("select count(*) from tenants where id = $1", tenant_id) == 1
    finally:
        await admin.execute(
            "delete from trades where tenant_id = $1 and rationale = 'survives reseed'", tenant_id
        )
        if created is not None:
            await admin.execute("delete from tenants where id = $1", created)
