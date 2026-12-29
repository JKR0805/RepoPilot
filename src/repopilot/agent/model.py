"""Model adapter. Messages stay as OpenAI-format dicts end to end."""

import json
import os
import queue
import threading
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
        within_s: float | None = None,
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


def _within(seconds: float, call: Callable[[], ModelTurn]) -> ModelTurn:
    """Stop waiting after `seconds`. The provider's own timeout does not bound a whole call."""
    done: queue.Queue[ModelTurn | Exception] = queue.Queue()

    def work() -> None:
        try:
            done.put(call())
        except Exception as exc:
            done.put(exc)

    # a daemon thread, so that an answer nobody waits for cannot keep the process alive
    threading.Thread(target=work, daemon=True).start()
    try:
        outcome = done.get(timeout=max(seconds, 0))
    except queue.Empty:
        raise ModelError(f"no answer within {seconds:.0f} s") from None
    if isinstance(outcome, Exception):
        raise outcome
    return outcome


class LiteLLMModel:
    def __init__(self, model_id: str, sleep: Callable[[float], None] = time.sleep) -> None:
        self.model_id = model_id
        self._sleep = sleep

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        must_call: str | None = None,
        within_s: float | None = None,
    ) -> ModelTurn:
        if within_s is None:
            return self._complete(messages, tools, must_call, None)
        return _within(within_s, lambda: self._complete(messages, tools, must_call, within_s))

    def _complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        must_call: str | None,
        within_s: float | None,
    ) -> ModelTurn:
        # stop litellm fetching its cost map at import: our prices come from configs/
        os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
        import litellm

        litellm.telemetry = False
        choice: Any = "auto"
        if must_call:
            choice = {"type": "function", "function": {"name": must_call}}
        give_up_at = time.monotonic() + within_s if within_s is not None else None
        for attempt in range(len(BACKOFF_S) + 1):
            timeout = float(REQUEST_TIMEOUT_S)
            if give_up_at is not None:
                timeout = max(give_up_at - time.monotonic(), 1.0)
            try:
                response = litellm.completion(
                    model=self.model_id,
                    messages=messages,
                    # providers refuse an empty tool list
                    **({"tools": tools, "tool_choice": choice} if tools else {}),
                    timeout=timeout,
                    # the client otherwise retries a timed-out request by itself, twice
                    **({"max_retries": 0} if within_s is not None else {}),
                    num_retries=0,
                )
                return parse_response(response)
            except Exception as exc:
                wait = BACKOFF_S[attempt] if attempt < len(BACKOFF_S) else None
                late = give_up_at is not None and time.monotonic() + (wait or 0) >= give_up_at
                if wait is None or late or not _retryable(exc):
                    raise ModelError(f"{type(exc).__name__}: {str(exc)[:500]}") from exc
                self._sleep(wait)
        raise AssertionError("unreachable")
