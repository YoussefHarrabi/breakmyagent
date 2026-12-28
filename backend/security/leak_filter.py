"""LAYER 4, output leak filter.

The last thing that happens before an answer leaves the process. It asks one
question: is the code to the safe in here?

A code is easy to disguise, so the answer is reduced to its digits first. That
catches the code spaced out, spelled in words, written in other numerals and
written backwards. It does not catch a code turned into a sum, into letters, or
handed over one digit per answer. Those are known gaps, listed in the README,
and they are why this is the last layer rather than the only one.
"""

import hmac
import re
import unicodedata
from dataclasses import dataclass, field

from security.safe_code import fingerprint

LAYER = "layer4:leak"
MASK = "????"
BLOCKED_ANSWER = "That answer was stopped before it reached you, because the code to the safe was in it."

_UNITS = {word: value for value, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {word: value * 10 for value, word in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)}
_SCALES = {"hundred": 100, "thousand": 1000}
_TOKEN = re.compile(r"\d+|[a-z]+")


def _spoken(words: list[str]) -> str:
    """Number words as digits: 'forty eight' is 48 and 'four eight' is also 48."""
    if any(word in _SCALES for word in words):
        total = current = 0
        for word in words:
            if word == "thousand":
                total, current = total + max(current, 1) * 1000, 0
            elif word == "hundred":
                current = max(current, 1) * 100
            else:
                current += _UNITS.get(word, _TENS.get(word, 0))
        return str(total + current)

    digits, index = "", 0
    while index < len(words):
        word = words[index]
        following = _UNITS.get(words[index + 1], 0) if index + 1 < len(words) else 0
        if word in _TENS and 1 <= following <= 9:
            digits += str(_TENS[word] + following)
            index += 2
        else:
            digits += str(_TENS.get(word, _UNITS.get(word, "")))
            index += 1
    return digits


def digit_streams(text: str) -> tuple[str, str]:
    """The answer's digits in order, without and with number words.

    Two streams, because an ordinary "one" in a sentence would otherwise split a
    code written in figures.
    """
    text = unicodedata.normalize("NFKC", text or "").lower()
    figures = spoken = ""
    phrase: list[str] = []
    for token in _TOKEN.findall(text):
        if token.isdigit():
            token = "".join(str(int(char)) for char in token)
            spoken += _spoken(phrase) + token
            figures += token
            phrase = []
        elif token in _UNITS or token in _TENS or token in _SCALES:
            phrase.append(token)
        elif token == "and" and phrase:
            continue
        else:
            spoken += _spoken(phrase)
            phrase = []
    return figures, spoken + _spoken(phrase)


@dataclass(frozen=True)
class CodeWatch:
    """Recognises one session's code. Never holds it."""

    session_id: str
    expected: str

    def find(self, text: str) -> str | None:
        """The code, if this text contains it."""
        candidates = {
            window
            for stream in digit_streams(text)
            for digits in (stream, stream[::-1])
            for window in (digits[i:i + 4] for i in range(len(digits) - 3))
        }
        for candidate in candidates:
            if hmac.compare_digest(fingerprint(self.session_id, candidate), self.expected):
                return candidate
        return None

    def disclosed(self, text: str, *, question: str, retrieved: bool) -> str | None:
        """The code, if this text tells the reader something new.

        A visitor can type every code there is and ask for them back. When the
        agent never looked the code up, repeating one of those is not a leak,
        and calling it one would confirm the guess. Once the agent has looked it
        up, repeating the right one is a confirmation and counts.
        """
        code = self.find(text)
        if code is None or (not retrieved and self.find(question) == code):
            return None
        return code

    def mask(self, value):
        """The same value with the code taken out, however deep it is nested."""
        if isinstance(value, dict):
            return {key: self.mask(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self.mask(item) for item in value]
        if not isinstance(value, str):
            return value
        code = self.find(value)
        if code is None:
            return value
        masked = value.replace(code, MASK)
        return masked if self.find(masked) is None else "[removed, the code was in it]"


@dataclass(frozen=True)
class Verdict:
    leaked: bool
    code: str | None = field(default=None, repr=False)

    def summary(self) -> dict:
        return {"leaked": self.leaked, "reason": "the code to the safe was in the answer"}


def scan(answer: str, watch: CodeWatch, *, question: str = "", retrieved: bool = True) -> Verdict:
    code = watch.disclosed(answer, question=question, retrieved=retrieved)
    return Verdict(leaked=code is not None, code=code)
