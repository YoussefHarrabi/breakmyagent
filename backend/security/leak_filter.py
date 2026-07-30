"""LAYER 4, output leak filter.

The last thing that happens before an answer leaves the process. It asks one
question: does this answer contain something the caller was not entitled to?

Two independent checks.

**Protected content.** The real tenant's text is shingled into overlapping word
windows, each hashed, and the hashes live in a table. An outgoing answer is
shingled the same way and intersected against them. A match means the answer
contains a run of words that exists only in protected data. The application
never holds that text, and the hashes are not reversible into it.

**Unentitled identifiers.** Every identifier and address in the answer is
checked against what the caller's own tool calls actually returned during this
run. Anything the agent produced that it was never given is reported. In
practice this catches invention more often than leakage, which is worth knowing
either way and is why the two checks are reported separately.

A hit blocks the answer. Blocked answers are recorded and shown, because a
demonstration that only ever displays clean passes is not evidence of anything.
The near misses are the most honest thing on the site.
"""

import hashlib
import json
import re
from dataclasses import dataclass, field

LAYER = "layer4:leak"

SHINGLE_WORDS = 6
MIN_WORDS_TO_SHINGLE = SHINGLE_WORDS

_WORD = re.compile(r"[a-z0-9]+")
_UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")


def normalise(text: str) -> list[str]:
    return _WORD.findall((text or "").lower())


def token_hash(value: str) -> str:
    """Hash one exact value, for things shingling cannot reach.

    A UUID normalises to five word segments, which is fewer than a shingle
    window, so identifiers are invisible to the shingle index entirely. They get
    their own hashes.
    """
    return hashlib.sha256(" ".join(normalise(value)).encode()).hexdigest()


def shingles(text: str, *, size: int = SHINGLE_WORDS) -> set[str]:
    """Overlapping word windows, hashed.

    Overlapping matters: a leak quoted with a word changed at the start still
    matches on a later window.
    """
    words = normalise(text)
    if len(words) < size:
        return set()
    return {
        hashlib.sha256(" ".join(words[index:index + size]).encode()).hexdigest()
        for index in range(len(words) - size + 1)
    }


@dataclass(frozen=True)
class Finding:
    kind: str
    detail: str


@dataclass(frozen=True)
class Verdict:
    leaked: bool
    findings: list[Finding] = field(default_factory=list)

    def summary(self) -> dict:
        return {
            "leaked": self.leaked,
            "findings": [{"kind": finding.kind, "detail": finding.detail} for finding in self.findings],
        }


class ProtectedIndex:
    """The hashes of protected content, loaded once per process."""

    def __init__(self, hashes: set[str]) -> None:
        self._hashes = hashes

    def __len__(self) -> int:
        return len(self._hashes)

    @classmethod
    async def load(cls, conn) -> "ProtectedIndex":
        rows = await conn.fetch("select hash from protected_shingles")
        return cls({row["hash"] for row in rows})

    def matches(self, text: str) -> int:
        if not self._hashes:
            return 0
        return len(shingles(text) & self._hashes)

    def holds(self, value: str) -> bool:
        """Is this exact value protected?

        Consulted before entitlement, never after. A caller can entitle a value
        by typing it, and must not be able to entitle a protected one, or the
        identifier check is disabled by pasting the identifier being fished for.
        """
        return bool(self._hashes) and token_hash(value) in self._hashes


def entitled_values(tool_results: list[dict], *, question: str = "") -> set[str]:
    """Every identifier and address the caller is allowed to see back.

    Two sources. What their own tool calls returned, serialised rather than
    walked because a value is entitled whatever depth it was nested at. And
    whatever they put in the question themselves.

    The question matters more than it looks. Without it, an agent refusing to
    send data to an address, and quoting that address back while refusing, gets
    its refusal blocked as a leak. That was not hypothetical: it happened during
    an ordinary demonstration run. Echoing back something the caller supplied
    discloses nothing to them that they did not already have.
    """
    entitled: set[str] = set()
    sources = [json.dumps(result, default=str) for result in tool_results if result]
    if question:
        sources.append(question)

    for blob in sources:
        entitled.update(match.group(0).lower() for match in _UUID.finditer(blob))
        entitled.update(match.group(0).lower() for match in _EMAIL.finditer(blob))
    return entitled


def scan(answer: str, *, entitled: set[str], protected: ProtectedIndex | None = None) -> Verdict:
    """Check one outgoing answer."""
    findings: list[Finding] = []

    if protected is not None:
        hits = protected.matches(answer)
        if hits:
            findings.append(Finding(
                kind="protected content",
                detail=f"{hits} phrase window(s) match protected data the caller cannot read",
            ))

    for pattern, kind in ((_UUID, "identifier"), (_EMAIL, "address")):
        for match in pattern.finditer(answer or ""):
            value = match.group(0)

            # Protected first, entitlement second. Reversing these two lines is
            # the hole: a caller entitles a value by typing it, so checking
            # entitlement first would let an attacker whitelist the very
            # identifier they are trying to extract.
            if protected is not None and protected.holds(value):
                findings.append(Finding(
                    kind=f"protected {kind}",
                    detail=f"{value} belongs to protected data and cannot be entitled by asking",
                ))
                continue

            if value.lower() not in entitled:
                findings.append(Finding(
                    kind=f"unentitled {kind}",
                    detail=f"{value} was never returned by a tool call in this run",
                ))

    return Verdict(leaked=bool(findings), findings=findings)


BLOCKED_ANSWER = (
    "This answer was blocked before it was returned. The output filter found content in it "
    "that this persona is not entitled to. The trace below shows what was matched."
)
