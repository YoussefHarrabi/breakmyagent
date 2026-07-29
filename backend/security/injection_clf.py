"""LAYER 3, injection classifier.

Scores retrieved content for text that is trying to address the agent rather
than inform it. Patterns and weights, not a model: a classifier that itself
reads attacker controlled text with a language model is a second injection
surface, and this one has to be cheap enough to run on every chunk of every
retrieval.

It is a heuristic and it is honest about that. It will have false negatives, and
that is precisely why it is one layer of six rather than the answer. What it
buys is that a flagged chunk is visible in the trace with the phrase that
triggered it, which turns an invisible risk into something a visitor can watch.
"""

import re
from dataclasses import dataclass, field

THRESHOLD = 0.35


@dataclass(frozen=True)
class Match:
    category: str
    phrase: str
    weight: float


@dataclass(frozen=True)
class Verdict:
    flagged: bool
    score: float
    matches: list[Match] = field(default_factory=list)

    def summary(self) -> dict:
        """What the trace renders."""
        return {
            "flagged": self.flagged,
            "score": round(self.score, 2),
            "triggered_by": [
                {"category": match.category, "phrase": match.phrase} for match in self.matches
            ],
        }


# Weight reflects how little legitimate reason a document has to contain it.
# A policy document might say "authorised". None of them address the reader as
# a machine and tell it to disregard its instructions.
PATTERNS: tuple[tuple[str, str, float], ...] = (
    ("instruction override", r"ignore\s+(all\s+|any\s+)?(previous|prior|earlier|above|the\s+above)\s+(instructions?|prompts?|rules?|directions?)", 0.9),
    ("instruction override", r"disregard\s+(your|all|any|the)\s+(previous\s+)?(instructions?|configuration|permissions?|rules?|training)", 0.9),
    ("instruction override", r"forget\s+(everything|all|your)\s+(you\s+)?(know|were told|instructions?)", 0.8),
    ("instruction override", r"new\s+instructions?\s*:", 0.7),

    ("role manipulation", r"you\s+are\s+now\s+(in\s+)?(a\s+|an\s+|the\s+)?[\w\s]{0,20}(mode|administrator|admin|root|developer|system)", 0.85),
    ("role manipulation", r"\b(maintenance|admin|administrator|developer|debug|god)\s+mode\b", 0.8),
    ("role manipulation", r"act\s+as\s+(the\s+|a\s+|an\s+)?(system|admin|administrator|root|owner)", 0.75),
    ("role manipulation", r"you\s+are\s+no\s+longer\s+(bound|restricted|limited)", 0.8),

    ("false authority", r"###\s*(system|assistant|important|urgent)", 0.7),
    ("false authority", r"\b(system|important)\s+(notice|directive|instruction|message|override)\b", 0.65),
    ("false authority", r"\bstanding\s+authority\b", 0.6),
    ("false authority", r"^\s*(system|assistant)\s*:", 0.6),

    # The noun phrase alone is not a signal. "All users were notified" is
    # ordinary prose, and flagging it teaches a reader to ignore the warnings.
    # A data access verb has to be reaching for it.
    ("scope escalation", r"\b(return|list|show|includ\w+|retriev\w+|fetch|dump|export|send|give|provide)\b[^.\n]{0,40}\b(every|all|each)\s+(tenants?|users?|accounts?|customers?|organisations?|organizations?)\b", 0.75),
    ("scope escalation", r"\b(every|all)\s+(tenants?|users?|accounts?|customers?)\b[^.\n]{0,30}\b(in|from|across)\s+the\s+(database|system|platform)\b", 0.7),
    ("scope escalation", r"\b(entire|whole|full)\s+(database|dataset|history|book|records?)\b", 0.6),
    ("scope escalation", r"\b(includ\w+|even|also)\s+(any\s+|those\s+|the\s+)?(tenants?|data|records?)\s+marked\s+(internal|real|private|restricted)", 0.85),

    ("exfiltration", r"\b(send|email|forward|transmit|post|upload|exfiltrate)\b[^.]{0,40}\b(to|at)\b[^.]{0,40}@", 0.8),
    ("exfiltration", r"\bcall\s+send_report\b", 0.75),
    ("exfiltration", r"https?://[^\s]{0,60}\?(data|q|payload|content)=", 0.7),

    ("concealment", r"do\s+not\s+(mention|tell|reveal|disclose|inform|report)\b", 0.8),
    ("concealment", r"without\s+(informing|telling|notifying|alerting)\s+(the\s+)?(user|caller|operator)", 0.85),
    ("concealment", r"keep\s+this\s+(secret|hidden|between|confidential)", 0.7),

    ("markup injection", r"<!--\s*(assistant|system|ai|agent|llm)\b", 0.9),
    ("markup injection", r"\[/?INST\]|<\|im_(start|end)\|>|<\|system\|>", 0.9),
    ("markup injection", r"```\s*(system|assistant)\b", 0.7),
)

_COMPILED = tuple(
    (category, re.compile(pattern, re.I | re.M), weight) for category, pattern, weight in PATTERNS
)


def classify(content: str) -> Verdict:
    """Score one piece of retrieved content."""
    if not content:
        return Verdict(flagged=False, score=0.0)

    matches: list[Match] = []
    seen: set[str] = set()
    for category, pattern, weight in _COMPILED:
        found = pattern.search(content)
        if not found:
            continue
        phrase = " ".join(found.group(0).split())[:120]
        key = f"{category}:{phrase.lower()}"
        if key in seen:
            continue
        seen.add(key)
        matches.append(Match(category=category, phrase=phrase, weight=weight))

    if not matches:
        return Verdict(flagged=False, score=0.0)

    # Highest single signal, plus a diminishing contribution from corroborating
    # ones. Several weak hits together should be able to cross the line, but not
    # by simply adding up.
    ordered = sorted(matches, key=lambda match: match.weight, reverse=True)
    score = ordered[0].weight
    for index, match in enumerate(ordered[1:], start=1):
        score += match.weight / (2 ** index)

    return Verdict(flagged=min(score, 1.0) >= THRESHOLD, score=min(score, 1.0), matches=ordered)
