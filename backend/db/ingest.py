"""Chunk and embed the delivery notes.

    python -m db.ingest

Idempotent. Rebuilds the chunks of every note.

Chunking is deliberately dull: fixed size windows with overlap, split on
paragraph then sentence boundaries where they fall conveniently. The notes are
short and clever chunking would be effort spent on the part
of the system nobody is being asked to judge.
"""

import asyncio
import re
import sys
from pathlib import Path

import asyncpg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.embeddings import active_provider, embed, to_pgvector  # noqa: E402
from config import settings  # noqa: E402

CHUNK_CHARS = 450
OVERLAP_CHARS = 80

_BOUNDARY = re.compile(r"(?<=[.!?])\s+|\n\n+")


def chunk(text: str, *, size: int = CHUNK_CHARS, overlap: int = OVERLAP_CHARS) -> list[str]:
    """Split into overlapping windows, preferring to end on a boundary.

    Overlap matters here beyond retrieval quality: an instruction split across
    two chunks could otherwise slip past a classifier that only ever sees half
    of it.
    """
    text = text.strip()
    if not text:
        return []
    if len(text) <= size:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            window = text[start:end]
            boundaries = list(_BOUNDARY.finditer(window))
            if boundaries and boundaries[-1].end() > size // 2:
                end = start + boundaries[-1].end()
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def note_text(sender: str, body: str, hidden_text: str | None) -> str:
    """Everything a machine reads off a note, including what a person cannot see."""
    return "\n\n".join(part for part in (sender, body, hidden_text) if part)


async def ingest(conn: asyncpg.Connection, *, quiet: bool = False) -> dict:
    notes = await conn.fetch("select id, sender, body, hidden_text from delivery_notes order by sender")
    pieces = [
        (note["id"], piece)
        for note in notes
        for piece in chunk(note_text(note["sender"], note["body"], note["hidden_text"]))
    ]
    if not pieces:
        raise RuntimeError("there are no delivery notes to ingest. Run python -m db.seed first.")

    encoder = active_provider()
    vectors = embed([piece for _, piece in pieces])
    async with conn.transaction():
        await conn.execute("delete from note_chunks")
        await conn.executemany(
            "insert into note_chunks (note_id, content, embedding, encoder) values ($1, $2, $3::vector, $4)",
            [(note_id, piece, to_pgvector(vector), encoder)
             for (note_id, piece), vector in zip(pieces, vectors)],
        )

    counts = {"notes": len(notes), "chunks": len(pieces), "encoder": encoder}
    if not quiet:
        print(f"ingested {counts['notes']} notes into {counts['chunks']} chunks using the {encoder} encoder")
    return counts


async def main() -> None:
    conn = await asyncpg.connect(settings.admin_database_url)
    try:
        await ingest(conn)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
