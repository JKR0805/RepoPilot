import pytest
from pydantic import ValidationError

from repopilot.schema import Limits, Task, ToolCall


def test_extra_fields_rejected() -> None:
    with pytest.raises(ValidationError):
        ToolCall(call_id="1", tool="finish", arguments={}, extra=1)  # type: ignore[call-arg]


def test_task_cannot_carry_gold_fields() -> None:
    with pytest.raises(ValidationError):
        Task.model_validate(
            {
                "instance_id": "a",
                "repo": "r",
                "base_commit": "c",
                "problem_statement": "p",
                "image_ref": "i",
                "test_command": ["pytest"],
                "source": "swebench",
                "patch": "gold",
            }
        )


def test_limit_defaults() -> None:
    limits = Limits()
    assert (limits.max_steps, limits.max_identical_calls) == (40, 3)
