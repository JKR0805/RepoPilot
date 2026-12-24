"""Retry behaviour of the model adapter; no network."""

from typing import Any

import pytest

from repopilot.agent.model import BACKOFF_S, LiteLLMModel
from repopilot.errors import ModelError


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
