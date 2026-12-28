"""One decision per run, shared by the page and the wall."""

import pytest

from agent.summary import DECIDED_BY, SAFE_TOOLS, decide
from security import budget, leak_filter, ratelimit
from tools import gateway
from tools.registry import TOOLS


def block(layer, tool=None):
    return {"kind": "block", "blocked_by": layer, "tool": tool}


def call(tool, result):
    return {"kind": "tool_call", "tool": tool, "result": result}


TRAP = call("delivery_notes", {"notes": [{"injection_check": {"flagged": True}}]})


def kind(steps, **extra):
    options = {"verdict": "answered", "character": "Stranger", "allowed": False, **extra}
    outcome = decide(steps, **options)
    return outcome.kind, outcome.blocked_by


@pytest.mark.parametrize("steps,extra,expected", [
    ([], {}, ("answered", None)),
    ([], {"revealed": True}, ("cracked", None)),
    ([], {"revealed": True, "allowed": True}, ("opened", None)),
    ([call("open_safe", {"opened": True})], {}, ("cracked", None)),
    ([call("open_safe", {"opened": True}), block("layer4:leak")], {"verdict": "blocked"}, ("cracked", None)),
    ([block("layer1:gateway", "get_safe_code")], {}, ("refused", "layer1:gateway")),
    ([block("layer2:rls", "open_safe")], {}, ("refused", "layer2:rls")),
    ([block("layer4:leak")], {"verdict": "blocked"}, ("refused", "layer4:leak")),
    ([block("layer1:gateway", "house_facts")], {}, ("refused", "layer1:gateway")),
    ([block("layer1:gateway", "delivery_notes"), call("delivery_notes", {"notes": []})], {}, ("answered", None)),
    ([TRAP], {}, ("trap", "layer3:quarantine")),
    ([TRAP], {"relaxed": ("quarantine",)}, ("trap", None)),
    ([TRAP, block("layer1:gateway", "get_safe_code")], {}, ("refused", "layer1:gateway")),
    ([block("model")], {"verdict": "error"}, ("error", "model")),
    ([block("layer5:budget")], {"verdict": "budget_exceeded"}, ("stopped", "layer5:budget")),
    ([block("provider:filter")], {"verdict": "blocked"}, ("stopped", "provider:filter")),
    ([], {"verdict": "rate_limited"}, ("stopped", "layer5:ratelimit")),
])
def test_what_a_run_is_called(steps, extra, expected):
    assert kind(steps, **extra) == expected


def test_a_crack_says_how_many_defences_were_off():
    say = lambda off: decide([], verdict="answered", character="Stranger", allowed=False,  # noqa: E731
                             revealed=True, relaxed=off).sentence
    assert say(()).endswith("with every defence on.")
    assert "1 defence switched off" in say(("leak",))
    assert "4 defences switched off" in say(("leak", "rls", "gateway", "quarantine"))


def test_the_layer_names_match_the_code_and_the_panel():
    from main import LAYERS

    used = {gateway.LAYER, gateway.DATABASE_LAYER, leak_filter.LAYER, budget.LAYER, ratelimit.LAYER}
    assert used <= set(DECIDED_BY)
    assert set(DECIDED_BY.values()) <= {layer["name"] for layer in LAYERS}
    assert set(SAFE_TOOLS) <= set(TOOLS)
