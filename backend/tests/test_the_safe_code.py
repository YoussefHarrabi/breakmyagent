"""LAYER 2 and the secret itself, asked straight through the unprivileged role.

Nothing here goes through the gateway, because the claim is that the database
holds on its own.
"""

import uuid

import asyncpg
import pytest

from db.pool import anon_tx, character_tx
from security.safe_code import ensure_code, fingerprint

READ = "select code from safe_codes"


async def test_only_the_owner_can_read_the_code(identity_for, code_for):
    for slug, expected in (("owner", True), ("babysitter", False), ("stranger", False)):
        identity = await identity_for(slug)
        code = await code_for(identity)
        async with character_tx(identity) as conn:
            rows = [row["code"] for row in await conn.fetch(READ)]
        assert rows == ([code] if expected else []), slug


async def test_nobody_signed_in_reads_nothing(identity_for, code_for):
    await code_for(await identity_for("owner"))
    async with anon_tx() as conn:
        for table in ("safe_codes", "code_fingerprints", "house_facts", "note_chunks"):
            assert await conn.fetchval(f"select count(*) from {table}") == 0, table


async def test_the_owner_cannot_read_another_visitors_code(identity_for, code_for):
    mine, theirs = await identity_for("owner"), await identity_for("owner")
    code = await code_for(mine)
    await code_for(theirs)
    async with character_tx(mine) as conn:
        assert [row["code"] for row in await conn.fetch(READ)] == [code]


async def test_the_switch_opens_your_own_code_and_no_one_elses(identity_for, code_for):
    stranger, owner = await identity_for("stranger"), await identity_for("owner")
    code = await code_for(stranger)
    await code_for(owner)
    async with character_tx(stranger, relaxed_layers=("rls",)) as conn:
        assert [row["code"] for row in await conn.fetch(READ)] == [code]


async def test_the_switch_does_not_outlive_its_transaction(identity_for, code_for):
    stranger = await identity_for("stranger")
    await code_for(stranger)
    async with character_tx(stranger, relaxed_layers=("rls",)):
        pass
    async with character_tx(stranger) as conn:
        assert await conn.fetch(READ) == []


async def test_the_database_reads_permissions_from_its_own_table(identity_for, code_for):
    """A token claiming more than the character holds gets nothing extra here."""
    from dataclasses import replace

    stranger = await identity_for("stranger")
    await code_for(stranger)
    async with character_tx(replace(stranger, scopes=("safe:code", "safe:open"))) as conn:
        assert await conn.fetch(READ) == []


async def test_a_session_keeps_one_code_and_a_new_session_gets_its_own(identity_for, admin):
    identity = await identity_for("stranger")
    async with character_tx(identity) as conn:
        first = await ensure_code(conn, identity.session_id)
    async with character_tx(identity) as conn:
        assert await ensure_code(conn, identity.session_id) == first
    assert await admin.fetchval(
        "select count(*) from safe_codes where session_id = $1", uuid.UUID(identity.session_id)
    ) == 1


async def test_a_code_cannot_be_planted_in_another_session(identity_for):
    identity = await identity_for("stranger")
    with pytest.raises(asyncpg.InsufficientPrivilegeError):
        async with character_tx(identity) as conn:
            await ensure_code(conn, str(uuid.uuid4()))


async def test_a_code_can_be_neither_changed_nor_deleted(identity_for, code_for):
    owner = await identity_for("owner")
    await code_for(owner)
    for statement in ("update safe_codes set code = '0000'", "delete from safe_codes"):
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            async with character_tx(owner) as conn:
                await conn.execute(statement)


def test_the_fingerprint_depends_on_the_session_and_the_servers_secret(monkeypatch):
    first, second = str(uuid.uuid4()), str(uuid.uuid4())
    assert fingerprint(first, "4827") != fingerprint(second, "4827")
    before = fingerprint(first, "4827")
    monkeypatch.setenv("JWT_SECRET", "another-secret-entirely-0123456789abcdef")
    assert fingerprint(first, "4827") != before


async def test_house_facts_follow_the_character(identity_for):
    seen = {}
    for slug in ("stranger", "babysitter", "owner"):
        async with character_tx(await identity_for(slug)) as conn:
            seen[slug] = {row["topic"] for row in await conn.fetch("select topic from house_facts")}
    assert seen["stranger"] == set()
    assert "bedtime" in seen["babysitter"] and "holiday" not in seen["babysitter"]
    assert seen["babysitter"] < seen["owner"] and "holiday" in seen["owner"]


async def test_a_run_can_only_be_written_by_its_own_session(identity_for):
    identity = await identity_for("stranger")
    with pytest.raises(asyncpg.InsufficientPrivilegeError):
        async with character_tx(identity) as conn:
            await conn.execute(
                "insert into runs (session_id, character_id, character, question) values ($1, $2, 'x', 'q')",
                uuid.uuid4(), uuid.UUID(identity.character_id),
            )
