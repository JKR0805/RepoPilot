"""Model adapter. Messages stay as OpenAI-format dicts end to end."""

import json
import os
import time
from collections.abc import Callable
from typing import Any, Protocol

from repopilot.errors import ModelError
from repopilot.schema import ModelTurn, ToolCall, Usage

# about four minutes in total: free tiers count requests per minute
BACKOFF_S = (2, 4, 8, 16, 32, 60, 60, 60)
REQUEST_TIMEOUT_S = 300


class Model(Protocol):
    model_id: str

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        must_call: str | None = None,
    ) -> ModelTurn: ...


def parse_arguments(text: str) -> dict[str, Any]:
    try:
        value = json.loads(text) if text.strip() else {}
    except json.JSONDecodeError:
        return {"__raw__": text}
    return value if isinstance(value, dict) else {"__raw__": text}


def _retryable(exc: Exception) -> bool:
    status = getattr(exc, "status_code", None)
    if isinstance(status, int) and (status == 429 or status >= 500):
        return True
    return type(exc).__name__ in {"RateLimitError", "Timeout", "APIConnectionError"}


def parse_response(response: Any) -> ModelTurn:
    message = response.choices[0].message
    calls = [
        ToolCall(
            call_id=call.id,
            tool=call.function.name or "",
            arguments=parse_arguments(call.function.arguments or ""),
        )
        for call in (message.tool_calls or [])
    ]
    usage = response.usage
    details = getattr(usage, "prompt_tokens_details", None)
    cached = getattr(details, "cached_tokens", None) or 0
    return ModelTurn(
        text=message.content or "",
        reasoning=getattr(message, "reasoning_content", None) or "",
        tool_calls=calls,
        usage=Usage(
            input_tokens=usage.prompt_tokens or 0,
            output_tokens=usage.completion_tokens or 0,
            cached_tokens=cached,
        ),
    )


class LiteLLMModel:
    def __init__(self, model_id: str, sleep: Callable[[float], None] = time.sleep) -> None:
        self.model_id = model_id
        self._sleep = sleep

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        must_call: str | None = None,
    ) -> ModelTurn:
        # stop litellm fetching its cost map at import: our prices come from configs/
        os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
        import litellm

        litellm.telemetry = False
        choice: Any = "auto"
        if must_call:
            choice = {"type": "function", "function": {"name": must_call}}
        for attempt in range(len(BACKOFF_S) + 1):
            try:
                response = litellm.completion(
                    model=self.model_id,
                    messages=messages,
                    tools=tools,
                    tool_choice=choice,
                    timeout=REQUEST_TIMEOUT_S,
                    num_retries=0,
                )
                return parse_response(response)
            except Exception as exc:
                if attempt == len(BACKOFF_S) or not _retryable(exc):
                    raise ModelError(f"{type(exc).__name__}: {str(exc)[:500]}") from exc
                self._sleep(BACKOFF_S[attempt])
        raise AssertionError("unreachable")
