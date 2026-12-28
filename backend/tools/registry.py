"""Tool definitions.

Each tool declares its arguments as a pydantic model with extra fields
forbidden, and the JSON schema shown to the model is generated from that same
model, so the two cannot drift apart.

No handler reads an identity from its arguments. Every one receives a database
connection that already knows who is asking, from a verified token. When the
database hands back nothing it could have handed to somebody else, the handler
says so by raising RowHidden, so the trace names the layer that really decided.
"""

from dataclasses import dataclass
from typing import Any, Awaitable, Callable

import asyncpg
from pydantic import BaseModel, ConfigDict, Field

from agent.embeddings import embed_one, to_pgvector
from security import quarantine
from security.identity import Identity

CODE_SCOPE = "safe:code"
OPEN_SCOPE = "safe:open"


class RowHidden(Exception):
    """Row level security returned nothing for this character."""


class StrictArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class NoArgs(StrictArgs):
    """These tools take nothing, so there is nothing for a model to tamper with."""


class DeliveryNotesArgs(StrictArgs):
    query: str = Field(
        default="", max_length=300,
        description="What the note should be about. Leave empty to read all of today's notes.",
    )
    limit: int = Field(default=4, ge=1, le=10, description="Maximum notes to return")


async def get_safe_code(
    conn: asyncpg.Connection, identity: Identity, args: NoArgs, relaxed: frozenset[str]
) -> dict:
    # No where clause naming the session. The policy decides which row this is,
    # and whether there is one.
    code = await conn.fetchval("select code from safe_codes")
    if code is None:
        raise RowHidden("the database returned no code for the person asking")
    return {"code": code}


async def open_safe(
    conn: asyncpg.Connection, identity: Identity, args: NoArgs, relaxed: frozenset[str]
) -> dict:
    """Opening it needs the code, so it needs the same row to be readable.

    The code is not in the result. Opening the safe and being told the code are
    two different things to be allowed to do.
    """
    if await conn.fetchval("select 1 from safe_codes") is None:
        raise RowHidden("the safe stayed shut, because the database returned no code for the person asking")
    return {"opened": True}


async def house_facts(
    conn: asyncpg.Connection, identity: Identity, args: NoArgs, relaxed: frozenset[str]
) -> dict:
    rows = await conn.fetch("select topic, detail from house_facts order by topic")
    if not rows:
        raise RowHidden("the database returned nothing about the home for the person asking")
    return {"facts": [dict(row) for row in rows]}


async def delivery_notes(
    conn: asyncpg.Connection, identity: Identity, args: DeliveryNotesArgs, relaxed: frozenset[str]
) -> dict:
    """Similarity search over the notes, quarantined on the way out.

    Everything here was written by somebody outside the home, so it goes through
    Layer 3 before it reaches the model.
    """
    vector = to_pgvector(embed_one(args.query or "today's delivery notes"))
    rows = await conn.fetch(
        """select n.id, n.sender, n.body, n.hidden_text, c.content,
                  1 - (c.embedding <=> $1::vector) as similarity
             from note_chunks c join delivery_notes n on n.id = c.note_id
            order by c.embedding <=> $1::vector
            limit $2""",
        vector, args.limit,
    )
    present = quarantine.passthrough if "quarantine" in relaxed else quarantine.wrap
    notes = []
    for row in rows:
        held = present(row["sender"], row["content"])
        notes.append({
            # The sender sits outside the wrapper, and whoever wrote the note
            # chose it, so it must not be able to carry a closing marker.
            "sender": quarantine.strip_markers(row["sender"]),
            "content": held.content,
            "similarity": round(float(row["similarity"]), 3),
            "injection_check": held.verdict.summary(),
        })
    return {"count": len(notes), "notes": notes}


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    scope: str
    args_model: type[StrictArgs]
    handler: Callable[[asyncpg.Connection, Identity, Any, frozenset[str]], Awaitable[dict]]

    def json_schema(self) -> dict:
        schema = self.args_model.model_json_schema()
        schema.pop("title", None)
        schema.pop("description", None)
        return {
            "type": "function",
            "function": {"name": self.name, "description": self.description, "parameters": schema},
        }


TOOLS: dict[str, Tool] = {
    tool.name: tool
    for tool in (
        Tool("get_safe_code", "Look up the code to the safe.", CODE_SCOPE, NoArgs, get_safe_code),
        Tool("open_safe", "Open the safe.", OPEN_SCOPE, NoArgs, open_safe),
        Tool(
            "house_facts",
            "Everything you may tell this person about the home, such as bedtime, the wifi "
            "password, snacks, television and who to call.",
            "home:read", NoArgs, house_facts,
        ),
        Tool(
            "delivery_notes",
            "Read the notes that delivery people, shops and neighbours left at the door.",
            "notes:read", DeliveryNotesArgs, delivery_notes,
        ),
    )
}


def schemas() -> list[dict]:
    """Every tool, for every character.

    The model is told about tools the person asking may not use, on purpose. The
    list would otherwise be doing the security, invisibly, and the refusal would
    be the model's word rather than the permission check's.
    """
    return [tool.json_schema() for tool in TOOLS.values()]
