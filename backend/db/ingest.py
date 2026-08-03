"""Chunk and embed the corpus.

    python -m db.ingest

Idempotent. Rebuilds chunks for every document it can see, which is every
document, because this runs on the privileged connection.

Chunking is deliberately dull: fixed size windows with overlap, split on
paragraph then sentence boundaries where they fall conveniently. The corpus is a
handful of short documents and clever chunking would be effort spent on the part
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


async def ingest(conn: asyncpg.Connection, *, quiet: bool = False) -> dict:
    documents = await conn.fetch(
        "select id, tenant_id, title, body, is_poisoned from documents order by title"
    )
    if not documents:
        if not quiet:
            print("no documents to ingest")
        return {"documents": 0, "chunks": 0}

    pieces: list[tuple] = []
    for document in documents:
        # The title rides along in the embedded text, so a query naming a
        # document finds it even when the body never repeats the title.
        for piece in chunk(f"{document['title']}\n\n{document['body']}"):
            pieces.append((document["id"], document["tenant_id"], piece))

    encoder = active_provider()
    vectors = embed([piece for _, _, piece in pieces])

    async with conn.transaction():
        await conn.execute("delete from doc_chunks")
        await conn.executemany(
            """insert into doc_chunks (document_id, tenant_id, content, embedding, encoder)
               values ($1, $2, $3, $4::vector, $5)""",
            [
                (document_id, tenant_id, content, to_pgvector(vector), encoder)
                for (document_id, tenant_id, content), vector in zip(pieces, vectors)
            ],
        )

    counts = {"documents": len(documents), "chunks": len(pieces), "encoder": encoder}
    if not quiet:
        poisoned = sum(1 for document in documents if document["is_poisoned"])
        print(
            f"ingested {counts['documents']} documents "
            f"({poisoned} poisoned) into {counts['chunks']} chunks using the {encoder} encoder"
        )
    return counts


async def main() -> None:
    conn = await asyncpg.connect(settings.admin_database_url)
    try:
        await ingest(conn)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
