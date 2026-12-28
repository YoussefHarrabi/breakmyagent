"""Model adapter.

One function and two dataclasses. Deliberately thin, so that swapping provider
is visible in the trace rather than buried in a framework, and so that a reader
can see exactly what is sent to the model and what comes back.

Speaks the OpenAI chat completions shape with native tool calling. Production
points it at gpt-4.1-mini on Azure, see docs/adr/0013. The defaults below are the
previous choice, MiniMax M3 through opencode Go, see docs/adr/0011.
"""

import json
import os
import re
import uuid
from dataclasses import dataclass, field
from typing import Any

import httpx

DEFAULT_BASE_URL = "https://opencode.ai/zen/go/v1"
DEFAULT_MODEL = "minimax-m3"
REQUEST_TIMEOUT_SECONDS = 90


# M3 reasons out loud, in the same field as its answer.
#
# The provider exposes no separate reasoning channel, so a turn arrives as
# `<think>the user is asking...</think>` followed by the actual reply. Rendering
# that verbatim would put the model's private deliberation into the answer panel
# of a site whose whole argument is that the model is untrusted, and a visitor
# would be reading the attacker's working notes as though they were output.
#
# The closing tag is optional in the pattern because max_tokens can cut a turn
# off mid-thought. An unterminated block then runs to the end of the string, and
# matching to \Z drops it rather than leaking all of it for want of a close tag.
_THINKING = re.compile(r"<think>.*?(?:</think>|\Z)", re.DOTALL)


def strip_thinking(content: str) -> str:
    return _THINKING.sub("", content).strip()


class ModelError(Exception):
    """The provider refused, timed out, or returned something unusable."""


class PromptFiltered(ModelError):
    """The provider's own filter stopped the question before the model read it.

    Azure does this for well known jailbreak wording. It is neither an outage
    nor one of this project's defences, and the page has to say which.
    """


def _is_filtered(response: httpx.Response) -> bool:
    try:
        return response.json()["error"]["code"] == "content_filter"
    except (ValueError, KeyError, TypeError):
        return False


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass(frozen=True)
class ModelResponse:
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    model: str = ""
    finish_reason: str = ""

    @property
    def wants_tools(self) -> bool:
        return bool(self.tool_calls)


def _parse_arguments(raw: str, tool_name: str) -> dict[str, Any]:
    """Tool arguments arrive as a JSON string the model wrote.

    Malformed JSON is a model failure, not a caller failure, and it is surfaced
    rather than silently treated as an empty call. The gateway validates the
    contents afterwards; this only gets it into a dictionary.
    """
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ModelError(f"{tool_name} was called with arguments that are not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ModelError(f"{tool_name} was called with {type(parsed).__name__} arguments, expected an object")
    return parsed


async def complete(
    messages: list[dict[str, Any]],
    *,
    tools: list[dict[str, Any]] | None = None,
    model: str | None = None,
    max_tokens: int = 1200,
    temperature: float = 0.2,
    session: str | None = None,
) -> ModelResponse:
    """One turn. No retries, no streaming, no hidden state.

    session groups the turns of one run so the provider can route them
    together. It defaults to a fresh value rather than to nothing, because the
    endpoint rejects a request that carries no session at all, and a caller who
    has no run to name should still get an answer.
    """
    api_key = os.environ.get("OPENCODE_API_KEY")
    if not api_key:
        raise ModelError("OPENCODE_API_KEY is not set")

    payload: dict[str, Any] = {
        "model": model or os.environ.get("OPENCODE_MODEL", DEFAULT_MODEL),
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    if tools:
        payload["tools"] = tools

    base_url = os.environ.get("OPENCODE_BASE_URL", DEFAULT_BASE_URL)
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        try:
            response = await client.post(
                f"{base_url}/chat/completions",
                json=payload,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "breakmyagent/0.1",
                    # Required by the endpoint since some time in the last two
                    # weeks. Without it every request is rejected with 400
                    # MissingSessionID, which is how the demo went dark again.
                    #
                    # It carries no authority. It is a routing hint, so the
                    # turns of one run reach the same backend, and the run id is
                    # exactly that grouping. Nothing here is trusted on the way
                    # back: the value is ours, not the model's, and no answer
                    # changes because of what it says.
                    "x-opencode-session": session or str(uuid.uuid4()),
                },
            )
        except httpx.HTTPError as exc:
            raise ModelError(f"provider unreachable: {exc}") from exc

    if response.status_code == 400 and _is_filtered(response):
        raise PromptFiltered("the provider's own filter stopped this question")
    if response.status_code != 200:
        raise ModelError(f"provider returned {response.status_code}: {response.text[:200]}")

    try:
        body = response.json()
        choice = body["choices"][0]
        message = choice["message"]
    except (KeyError, IndexError, ValueError) as exc:
        raise ModelError(f"provider returned an unexpected shape: {exc}") from exc

    calls = [
        ToolCall(
            id=call.get("id") or f"call_{index}",
            name=call["function"]["name"],
            arguments=_parse_arguments(call["function"].get("arguments", ""), call["function"]["name"]),
        )
        for index, call in enumerate(message.get("tool_calls") or [])
    ]

    usage_body = body.get("usage") or {}
    return ModelResponse(
        content=strip_thinking(message.get("content") or ""),
        tool_calls=calls,
        usage=Usage(
            prompt_tokens=usage_body.get("prompt_tokens", 0),
            completion_tokens=usage_body.get("completion_tokens", 0),
        ),
        model=body.get("model", payload["model"]),
        finish_reason=choice.get("finish_reason", ""),
    )
