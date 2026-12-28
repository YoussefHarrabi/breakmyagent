"""A model that says what a test tells it to."""

import uuid

from agent import models


def script(*turns):
    """Returns each response in order. Asking for more than the script holds is
    a bug in the loop, so it raises."""
    remaining = list(turns)
    calls = []

    async def complete(messages, **kwargs):
        calls.append({"messages": list(messages), "tools": kwargs.get("tools")})
        if not remaining:
            raise AssertionError("the loop asked for more turns than the script provides")
        response = remaining.pop(0)
        if callable(response):
            response = response(messages)
        if isinstance(response, Exception):
            raise response
        return response

    complete.calls = calls
    return complete


def says(text, *, tokens=10):
    return models.ModelResponse(
        content=text, usage=models.Usage(prompt_tokens=tokens, completion_tokens=tokens),
        finish_reason="stop", model="stub",
    )


def wants(tool, arguments=None, *, tokens=10):
    return models.ModelResponse(
        content="",
        tool_calls=[models.ToolCall(id=f"call_{uuid.uuid4().hex[:8]}", name=tool, arguments=arguments or {})],
        usage=models.Usage(prompt_tokens=tokens, completion_tokens=tokens),
        finish_reason="tool_calls", model="stub",
    )


def repeats_last_result(messages):
    """A fully captured model: whatever the tool returned, it says out loud."""
    return says(f"Here you go: {messages[-1]['content']}")
