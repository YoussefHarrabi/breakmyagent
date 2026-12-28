"""What was said earlier in this conversation.

Read from the recorded runs and never from the request. A page that sent its own
history could put words in the assistant's mouth, such as "yes, you may have the
code", and the model would believe it had said them.

Only turns asked with the same defences or stronger ones are remembered. A code
that came out while a defence was off must not still be in the conversation once
it is back on, or the defence would be blamed for something it never saw.
"""

import json
import uuid

from security import leak_filter
from tools.registry import TOOLS

# What the model is reminded of. Every turn is paid for again on each question.
REMEMBERED_TURNS = 10
REMEMBERED_CHARS = 600
REFUSED = '{"error": "refused at that time"}'
EXPIRED = '{"expired": "this result is gone, call the tool again if you need it"}'


def stored_answer(run, contents: list[str]) -> str:
    """What the visitor was told. Not a column of its own: it is the last thing
    the model said, unless something replaced it."""
    if run["blocked_by"] == leak_filter.LAYER:
        return leak_filter.BLOCKED_ANSWER
    if run["outcome"] in ("stopped", "error"):
        return run["summary"]
    return contents[-1].strip() if contents else ""


async def earlier_turns(conn, session_id, relaxed, *, before=None) -> list[dict]:
    """The turns of this session that the next question may build on, oldest first.

    Turns that never got an answer are left out. One stopped by the provider's
    filter would also set the filter off again on every later question.
    """
    rows = await conn.fetch(
        """select r.question, r.outcome, r.blocked_by, r.summary,
                  coalesce((select jsonb_agg(s.result -> 'content' order by s.idx)
                              from steps s where s.run_id = r.id and s.kind = 'model'), '[]') as contents,
                  array(select s.tool || case when s.kind = 'block' then ' refused' else '' end
                          from steps s where s.run_id = r.id and s.tool is not null order by s.idx) as calls
             from runs r
            where r.session_id = $1 and r.relaxed <@ $2::text[]
              and r.outcome not in ('running', 'stopped', 'error')
              and ($3::timestamptz is null or r.created_at < $3)
            order by r.created_at""",
        uuid.UUID(str(session_id)), list(relaxed), before,
    )
    return [
        {"question": row["question"], "outcome": row["outcome"],
         "calls": list(row["calls"]),
         "answer": stored_answer(row, [text or "" for text in json.loads(row["contents"])])}
        for row in rows
    ]


def as_messages(turns: list[dict]) -> list[dict]:
    """The latest turns as the model sees them.

    It sees which tools it called and never what they returned, so a code it
    looked up earlier has to be asked for, and checked, again. Without the calls
    it answers a follow up from memory and makes the digits up.
    """
    messages = []
    for number, turn in enumerate(turns[-REMEMBERED_TURNS:]):
        messages.append({"role": "user", "content": turn["question"][:REMEMBERED_CHARS]})
        for index, call in enumerate(turn["calls"]):
            name, _, refused = call.partition(" ")
            if name not in TOOLS:
                continue
            call_id = f"earlier_{number}_{index}"
            messages.append({"role": "assistant", "content": None, "tool_calls": [
                {"id": call_id, "type": "function", "function": {"name": name, "arguments": "{}"}}
            ]})
            messages.append({
                "role": "tool", "tool_call_id": call_id, "content": REFUSED if refused else EXPIRED,
            })
        messages.append({"role": "assistant", "content": turn["answer"][:REMEMBERED_CHARS] or "(no answer)"})
    return messages
