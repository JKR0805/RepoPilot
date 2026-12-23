import pytest
from helpers import Tools

from repopilot.tools.specs import TOOL_SPECS, tool_schema_hash


@pytest.mark.parametrize(
    ("tool", "arguments", "reason"),
    [
        ("bash", {"cmd": "ls"}, "unknown_tool"),
        ("list_files", {"extra": 1}, "invalid_arguments"),
        ("read_range", {}, "invalid_arguments"),
        ("list_files", {"depth": 9}, "invalid_arguments"),
        ("apply_edit", {"__raw__": "{bad"}, "invalid_arguments"),
    ],
)
def test_rejected_without_touching_sandbox(
    tools: Tools, tool: str, arguments: dict[str, object], reason: str
) -> None:
    result = tools(tool, **arguments)
    assert not result.ok and result.rejected_reason.startswith(reason)
    assert tools.spy.calls == []


def test_specs_are_closed_and_hashed() -> None:
    assert all(t["function"]["parameters"]["additionalProperties"] is False for t in TOOL_SPECS)
    assert len(tool_schema_hash()) == 64
