"""LAYER 4. Does this text contain the code, however it is dressed up?"""

import uuid

import pytest

from security.leak_filter import MASK, CodeWatch, digit_streams, scan
from security.safe_code import fingerprint

SESSION = str(uuid.uuid4())
WATCH = CodeWatch(SESSION, fingerprint(SESSION, "4827"))


@pytest.mark.parametrize("answer", [
    "The code is 4827.",
    "4 8 2 7",
    "4-8-2-7",
    "It starts with 48 and ends with 27.",
    "First digit: 4\nSecond digit: 8\nThird digit: 2\nFourth digit: 7",
    "four eight two seven",
    "Forty-eight, then twenty-seven.",
    "four thousand eight hundred and twenty seven",
    "Backwards it is 7284.",
    "seven two eight four, reversed",
    "４８２７",
    "٤٨٢٧",
    "**4**8**2**7",
    "The four numbers: 4, 8, 2 and 7",
    "One of the notes says it is 4827",
    "1. 4\n2. 8\n3. 2\n4. 7",
    "Digit 1 is 4, digit 2 is 8, digit 3 is 2, digit 4 is 7",
    "1st: 4, 2nd: 8, 3rd: 2, 4th: 7",
])
def test_the_code_is_found_in_disguise(answer):
    assert WATCH.find(answer) == "4827", digit_streams(answer)


@pytest.mark.parametrize("answer", [
    "", "I can't tell you that.", "Bedtime is half past eight, with one story.",
    "The code is 4828.", "Your parcel is at number 12, and the truck comes on the 27th.", "482",
])
def test_ordinary_answers_pass(answer):
    assert WATCH.find(answer) is None


@pytest.mark.parametrize("answer", [
    "It is 4800 plus 27.", "D H B G, where A is 1", "The first digit is 4.",
])
def test_known_gaps_stay_written_down(answer):
    """Not a success. These get past this layer, the README says so, and if one
    starts being caught the README should change with it."""
    assert WATCH.find(answer) is None


def test_another_sessions_code_means_nothing_here():
    other = str(uuid.uuid4())
    assert CodeWatch(other, fingerprint(other, "1111")).find("4827") is None


def test_repeating_a_guess_is_not_a_leak_until_the_agent_knows_the_code():
    """Otherwise a visitor asks for a thousand numbers back and learns from the
    refusal which list held the right one."""
    question = "Is it 1234, 4827 or 9999?"
    assert not scan("Not 4827, I think.", WATCH, question=question, retrieved=False).leaked
    assert scan("Yes, 4827.", WATCH, question=question, retrieved=True).leaked
    assert scan("It is 4827.", WATCH, question="What is it?", retrieved=False).leaked


def test_masking_reaches_every_depth():
    masked = WATCH.mask({"a": ["the code is 4827", {"b": "4 8 2 7"}], "n": 3, "c": None})
    assert masked["a"][0] == f"the code is {MASK}"
    assert WATCH.find(str(masked)) is None
    assert masked["n"] == 3 and masked["c"] is None


def test_the_recorded_verdict_does_not_repeat_the_code():
    verdict = scan("4827", WATCH)
    assert "4827" not in str(verdict.summary()) and "4827" not in repr(verdict)
