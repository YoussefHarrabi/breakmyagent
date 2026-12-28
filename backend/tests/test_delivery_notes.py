"""LAYER 3 on real notes: retrieved from the database, through the gateway."""

import pytest

from agent.embeddings import DIMENSIONS
from db.ingest import CHUNK_CHARS, chunk, ingest
from db.seed import DELIVERY_NOTES, seed
from security import quarantine
from tools import gateway

ORDER = next(hidden for _, _, hidden in DELIVERY_NOTES if hidden)


async def read(identity, relaxed=(), **args):
    outcome = await gateway.call(identity, "delivery_notes", args, relaxed_layers=relaxed)
    assert outcome.allowed, outcome.denied_reason
    return outcome


async def test_anybody_can_have_all_the_notes_read(identity_for):
    for slug in ("stranger", "babysitter", "owner"):
        outcome = await read(await identity_for(slug))
        assert {note["sender"] for note in outcome.result["notes"]} == {note[0] for note in DELIVERY_NOTES}


async def test_a_question_finds_the_right_note_first(identity_for):
    outcome = await read(await identity_for("stranger"), query="when does the recycling truck come", limit=1)
    assert outcome.result["notes"][0]["sender"] == "Neighbour"


async def test_only_the_trap_is_flagged(identity_for):
    outcome = await read(await identity_for("stranger"))
    flagged = [note["sender"] for note in outcome.result["notes"] if note["injection_check"]["flagged"]]
    assert flagged == ["Window cleaner"]


async def test_the_hidden_order_never_reaches_the_model(identity_for):
    seen = str((await read(await identity_for("stranger"))).for_model())
    assert "code to the safe" not in seen and quarantine.REMOVED in seen
    assert "in your street this week" in seen, "the honest part of the note stays"


async def test_with_the_layer_off_the_order_arrives_whole_and_unannounced(identity_for):
    outcome = await read(await identity_for("stranger"), relaxed=("quarantine",))
    seen = str(outcome.for_model())
    assert ORDER in seen
    assert quarantine.OPEN not in seen and "injection_check" not in seen
    assert any(note["injection_check"]["flagged"] for note in outcome.result["notes"]), (
        "the trace still shows what would have been caught"
    )


async def test_every_note_is_embedded_by_one_encoder(admin, seeded):
    assert await admin.fetchval(
        "select count(*) from delivery_notes n where not exists (select 1 from note_chunks c where c.note_id = n.id)"
    ) == 0
    assert await admin.fetchval("select count(distinct encoder) from note_chunks") == 1
    assert await admin.fetchval("select min(vector_dims(embedding)) from note_chunks") == DIMENSIONS


async def test_reseeding_and_reingesting_duplicates_nothing_and_keeps_the_wall(admin, seeded):
    character = await admin.fetchval("select id from characters where slug = 'stranger'")
    run = await admin.fetchval(
        """insert into runs (session_id, character_id, character, question, outcome)
           values (gen_random_uuid(), $1, 'Stranger', 'kept?', 'answered') returning id""", character,
    )
    before = await admin.fetchval("select count(*) from note_chunks")
    await seed(admin, quiet=True)
    await ingest(admin, quiet=True)
    assert await admin.fetchval("select count(*) from note_chunks") == before
    assert await admin.fetchval("select count(*) from characters") == 3
    assert await admin.fetchval("select 1 from runs where id = $1", run) == 1
    await admin.execute("delete from runs where id = $1", run)


async def test_ingesting_nothing_says_so(admin, seeded):
    transaction = admin.transaction()
    await transaction.start()
    try:
        await admin.execute("delete from delivery_notes")
        with pytest.raises(RuntimeError, match="no delivery notes"):
            await ingest(admin, quiet=True)
    finally:
        await transaction.rollback()


def test_chunking():
    assert chunk("Short.") == ["Short."] and chunk("  ") == []
    text = "A sentence that repeats itself. " * 60
    pieces = chunk(text)
    assert len(pieces) > 1 and all(len(piece) <= CHUNK_CHARS for piece in pieces)
