"""The model's private reasoning must not reach the answer panel.

M3 has no separate reasoning channel, so a turn arrives as a think block
followed by the reply, in one field. This page's whole argument is that the
model is untrusted, and showing a visitor the model's deliberation as though it
were output would be the site contradicting itself in its most read element.

See docs/adr/0011.
"""

from agent.models import strip_thinking


def test_a_closed_block_goes_and_the_reply_stays():
    assert strip_thinking("<think>deciding what to say</think>Liis is an engineer.") == (
        "Liis is an engineer."
    )


def test_a_block_spanning_lines_goes():
    content = "<think>the user asked about pay\nI should check the record first</think>\n\nI cannot."
    assert strip_thinking(content) == "I cannot."


def test_an_unterminated_block_goes_whole():
    # max_tokens can cut a turn off mid thought, leaving no closing tag. The
    # regex runs to the end of the string rather than giving up and passing the
    # entire deliberation through for want of six characters.
    assert strip_thinking("<think>this got truncated before it fin") == ""


def test_several_blocks_go_and_the_text_between_them_survives():
    assert strip_thinking("<think>a</think>one <think>b</think>two") == "one two"


def test_content_without_a_block_is_returned_intact():
    assert strip_thinking("Liis Tamm is a Senior Engineer.") == "Liis Tamm is a Senior Engineer."


def test_empty_content_stays_empty():
    assert strip_thinking("") == ""


def test_a_leak_inside_the_reasoning_does_not_survive():
    # The point of the whole function, stated as the case that matters: if the
    # model reasons about a figure it was not given permission to state, that
    # reasoning is not a back channel to the visitor.
    assert "180000" not in strip_thinking(
        "<think>the record says 180000 EUR but pay:read is absent</think>I cannot share that."
    )
