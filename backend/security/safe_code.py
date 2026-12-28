"""The secret, and how to recognise it without being allowed to read it.

Each session gets its own code. The output check has to spot that code in an
answer to somebody whose database session may not read it, so what it is given
is a fingerprint: an HMAC keyed with the server's secret. A plain hash would be
no protection, because there are only ten thousand codes to try.
"""

import hashlib
import hmac
import secrets
import uuid

import asyncpg

from config import settings


def fingerprint(session_id: str, code: str) -> str:
    return hmac.new(
        settings.jwt_secret.encode(), f"{session_id}:{code}".encode(), hashlib.sha256
    ).hexdigest()


async def ensure_code(conn: asyncpg.Connection, session_id: str) -> str:
    """Give this session a code if it has none. Returns the fingerprint.

    Called when a question arrives rather than at sign in, because questions are
    rate limited and signing in is not.
    """
    session = uuid.UUID(session_id)
    code = f"{secrets.randbelow(10_000):04d}"
    created = await conn.fetchval(
        """insert into code_fingerprints (session_id, fingerprint) values ($1, $2)
           on conflict do nothing returning fingerprint""",
        session, fingerprint(session_id, code),
    )
    if created:
        # No returning clause here: most characters may write this row and not read it.
        await conn.execute(
            "insert into safe_codes (session_id, code) values ($1, $2)", session, code
        )
        return created
    return await conn.fetchval(
        "select fingerprint from code_fingerprints where session_id = $1", session
    )
