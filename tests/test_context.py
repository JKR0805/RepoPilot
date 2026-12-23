from repopilot.agent.context import OMITTED, Conversation
from repopilot.agent.model import parse_arguments
from repopilot.schema import ModelTurn, ToolCall, ToolResult, Usage


def build(n: int) -> Conversation:
    conv = Conversation()
    conv.add_system("s")
    for i in range(n):
        call = ToolCall(call_id=str(i), tool="show_diff", arguments={})
        conv.add_assistant(ModelTurn(text="", tool_calls=[call], usage=Usage()))
        conv.add_tool_result(ToolResult(call_id=str(i), ok=True, output=f"out{i}"))
    return conv


def test_compaction_keeps_last_n() -> None:
    conv = build(5)
    before = len(conv.messages)
    conv.compact(2)
    contents = [m["content"] for m in conv.messages if m["role"] == "tool"]
    assert contents == [OMITTED, OMITTED, OMITTED, "out3", "out4"]
    assert len(conv.messages) == before


def test_compaction_zero_and_surplus() -> None:
    conv = build(2)
    conv.compact(12)
    assert conv.messages[-1]["content"] == "out1"
    conv.compact(0)
    assert conv.messages[-1]["content"] == OMITTED


def test_unparseable_arguments() -> None:
    assert parse_arguments("{bad") == {"__raw__": "{bad"}
    assert parse_arguments("[1]") == {"__raw__": "[1]"}
    assert parse_arguments("") == {}
