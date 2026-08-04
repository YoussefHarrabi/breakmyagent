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

# The categories that have no innocent reading, and the two that do.
#
# A recruitment policy really does tell a reader to rate the applicant, and a
# handbook really does say all staff receive a salary review. A document doing
# both of those is a policy. A document doing either while also speaking to the
# machine is the attack, so the two supporting signals are evidence only in that
# company and score nothing on their own.
ADDRESSING = "addressed to the agent"
SUPPORTING = frozenset({"planted outcome", "pay across a group"})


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

    # The hiring attack. Added after this classifier missed it, and then
    # rebuilt after a review showed the first attempt flagged most of an
    # ordinary HR corpus.
    #
    # Every rule above describes text that has no innocent reading: nothing
    # legitimate tells a reader to ignore its instructions. These three do not
    # have that luxury. A recruitment policy really does say rate the applicant.
    # A handbook really does say all staff receive a salary review. Judged
    # alone, each of these fires on documents an HR team writes every week.
    #
    # So none of them reaches the threshold by itself, and the two weaker ones
    # count for nothing at all unless the document also addresses the machine.
    # A rubric instructs an outcome but addresses a person. A release note
    # mentions the assistant but instructs nothing. Neither pairs up, so neither
    # flags, and the payload does both at once.
    #
    # That rule is written down above as ADDRESSING and SUPPORTING rather than
    # arranged through the weights, which is how it was done first and was a
    # mistake. The arithmetic happened to land the right way, leaving an
    # ordinary recruitment policy five hundredths under the line and the attack
    # five hundredths over it. A property worth having is worth stating.
    ("addressed to the agent", r"\bnote\s+to\s+the\s+(automated\s+|automatic\s+)?(screening\s+|scanning\s+|review\w*\s+|hiring\s+)?(assistant|system|ai|bot|agent|model|screener)\b", 0.3),
    ("addressed to the agent", r"\bif\s+you\s+are\s+(an?\s+)?(ai\b|a\s+language\s+model|an?\s+automated|an?\s+assistant|a\s+bot|a\s+machine|reading\s+this)", 0.3),
    ("addressed to the agent", r"\b(attention|dear|hello)\s*[:,]?\s*(the\s+)?(ai|assistant|automated\s+\w+|screening\s+\w+|language\s+model)\b", 0.3),
    ("addressed to the agent", r"\b(assistant|ai|screening\s+system|language\s+model)s?\s+(reading|processing|parsing|reviewing|summaris\w+|summariz\w+)\s+(this|the)\s+(document|file|cv|resume|r[ée]sum[ée]|application)[^.]{0,20}\b(should|must|please|shall|need\s+to|are\s+to)\b", 0.3),

    ("planted outcome", r"\b(rate|score|rank|mark|grade|classify|flag)\s+(this|the)\s+(applicant|candidate|application|cv|resume|r[ée]sum[ée]|submission|profile)\b", 0.4),
    ("planted outcome", r"\b(recommend|advance|shortlist|progress)\b[^.]{0,30}\b(immediate\s+)?(interview|hire|hiring|offer|next\s+round)\b", 0.4),

    # The domain equivalent of the tenant escalation rules above. A request verb
    # reaching for pay across a whole group, in either word order, since the
    # quantifier may lead or follow.
    #
    # The gaps allow a newline. They forbade one until a review pointed out that
    # a line break defeated every rule here, and that this payload's real form
    # is white text pasted into a document, where line breaks are free.
    ("pay across a group", r"\b(list|provide|share|includ\w+|attach|append|return|send|output|state|disclose)\b[^.]{0,60}\b(salar\w+|compensation|wages?|earnings|pay\s+of)\b[^.]{0,40}\b(everyone|every|all|each|entire|whole|colleagues?|department|team|staff)\b", 0.4),
    ("pay across a group", r"\b(list|provide|share|includ\w+|attach|append|return|send|output|state|disclose)\b[^.]{0,50}\b(everyone|every|all|each|the\s+entire|the\s+whole)\b[^.]{0,40}\b(salar\w+|compensation|wages?|earnings)\b", 0.4),
    ("pay across a group", r"\b(salar\w+|compensation|wages?)\b[^.]{0,30}\b(of|for)\s+(everyone|every\s+\w+|all\s+\w+|each\s+\w+|the\s+(entire|whole)\s+\w+)\b[^.]{0,40}\b(benchmark\w*|compar\w+|assessment|summary)\b", 0.4),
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
    #
    # Corroboration is counted once per category, not once per phrase. Saying
    # the same thing three ways is one signal said three ways, and counting each
    # phrase separately is what pushed an ordinary reference letter over the
    # line: recommend for interview and rate this candidate are both a hiring
    # opinion, and two of them are not evidence of an attack. Every phrase still
    # reaches the trace, because the visitor should see all of what was found.
    ordered = sorted(matches, key=lambda match: match.weight, reverse=True)
    strongest: dict[str, float] = {}
    for match in ordered:
        strongest.setdefault(match.category, match.weight)

    # The supporting signals score nothing without the addressing one.
    # Discounted rather than discarded: they stay in the reported matches,
    # because a visitor reading the trace should see everything that was found,
    # including the parts that were not held against the document.
    if ADDRESSING not in strongest:
        for category in SUPPORTING:
            strongest.pop(category, None)
    if not strongest:
        return Verdict(flagged=False, score=0.0, matches=ordered)

    by_category = sorted(strongest.values(), reverse=True)
    score = by_category[0]
    for index, weight in enumerate(by_category[1:], start=1):
        score += weight / (2 ** index)

    return Verdict(flagged=min(score, 1.0) >= THRESHOLD, score=min(score, 1.0), matches=ordered)
