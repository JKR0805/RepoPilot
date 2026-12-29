"""Retry behaviour of the model adapter; no network."""

import threading
import time
from types import SimpleNamespace
from typing import Any

import pytest

from repopilot.agent.model import BACKOFF_S, LiteLLMModel, parse_response
from repopilot.errors import ModelError
from repopilot.review.reviewer import problems
from repopilot.schema import ModelTurn, Usage


class _RateLimited(Exception):
    status_code = 429


def test_rate_limit_is_retried_for_minutes_then_raised(monkeypatch: pytest.MonkeyPatch) -> None:
    import litellm

    def refuse(**kwargs: Any) -> None:
        raise _RateLimited("slow down")

    monkeypatch.setattr(litellm, "completion", refuse)
    waits: list[float] = []
    with pytest.raises(ModelError):
        LiteLLMModel("provider/model", sleep=waits.append).complete([], [])
    assert waits == list(BACKOFF_S)
    assert sum(waits) >= 180


@pytest.mark.parametrize(
    ("extra", "expected"),
    [({"reasoning_content": "because"}, "because"), ({"reasoning_content": None}, ""), ({}, "")],
)
def test_reasoning_is_read_when_the_provider_sends_it(extra: dict[str, Any], expected: str) -> None:
    message = SimpleNamespace(content="hi", tool_calls=None, **extra)
    response = SimpleNamespace(
        choices=[SimpleNamespace(message=message)],
        usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1),
    )
    assert parse_response(response).reasoning == expected


@pytest.mark.parametrize(
    ("must_call", "expected"),
    [(None, "auto"), ("finish", {"type": "function", "function": {"name": "finish"}})],
)
def test_a_required_call_is_sent_as_tool_choice(
    monkeypatch: pytest.MonkeyPatch, must_call: str | None, expected: Any
) -> None:
    import litellm

    sent: dict[str, Any] = {}

    def answer(**kwargs: Any) -> Any:
        sent.update(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="", tool_calls=None))],
            usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1),
        )

    monkeypatch.setattr(litellm, "completion", answer)
    LiteLLMModel("provider/model").complete([], [{"type": "function"}], must_call)
    assert sent["tool_choice"] == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Looks fine.\nACCEPT", None),
        ("Fails for None.\n\n**REVISE**", "Fails for None."),
        ("I would not ACCEPT this: x breaks.\nREVISE", "I would not ACCEPT this: x breaks."),
        ("no verdict", None),
        ("REVISE\n\nThe change breaks x.", "The change breaks x."),
        ("REVISE", None),
    ],
)
def test_reviewer_answers(text: str, expected: str | None) -> None:
    assert problems(ModelTurn(text=text, tool_calls=[], usage=Usage())) == expected


def test_a_deadline_stops_the_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    import litellm

    timeouts: list[float] = []

    def refuse(**kwargs: Any) -> None:
        timeouts.append(kwargs["timeout"])
        raise _RateLimited("slow down")

    monkeypatch.setattr(litellm, "completion", refuse)
    with pytest.raises(ModelError):
        LiteLLMModel("provider/model", sleep=lambda s: None).complete([], [], within_s=10)
    assert 1 < len(timeouts) < len(BACKOFF_S) and max(timeouts) <= 10


def test_a_deadline_holds_when_the_provider_does_not_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import litellm

    release = threading.Event()
    monkeypatch.setattr(litellm, "completion", lambda **kwargs: release.wait(30))
    started = time.monotonic()
    with pytest.raises(ModelError, match="no answer within"):
        LiteLLMModel("provider/model").complete([], [], within_s=0.3)
    assert time.monotonic() - started < 5
    release.set()
