"""The transcript, and the one compaction rule shared by every configuration."""

import json
from typing import Any

from repopilot.schema import ModelTurn, ToolResult

OMITTED = "[output omitted to save context; call the tool again if needed]"


class Conversation:
    def __init__(self, messages: list[dict[str, Any]] | None = None) -> None:
        self.messages = [dict(m) for m in messages or []]

    def add_system(self, text: str) -> None:
        self.messages.append({"role": "system", "content": text})

    def add_user(self, text: str) -> None:
        self.messages.append({"role": "user", "content": text})

    def add_assistant(self, turn: ModelTurn, keep_reasoning: bool = False) -> None:
        message: dict[str, Any] = {"role": "assistant", "content": turn.text or None}
        if keep_reasoning and turn.reasoning:
            message["reasoning_content"] = turn.reasoning
        if turn.tool_calls:
            message["tool_calls"] = [
                {
                    "id": c.call_id,
                    "type": "function",
                    "function": {"name": c.tool, "arguments": json.dumps(c.arguments)},
                }
                for c in turn.tool_calls
            ]
        elif not turn.text:
            message["content"] = "(no content)"
        self.messages.append(message)

    def add_tool_result(self, result: ToolResult) -> None:
        self.messages.append(
            {"role": "tool", "tool_call_id": result.call_id, "content": result.output}
        )

    def append_note(self, note: str) -> None:
        """Add a line to the last tool result, which is where the model looks next."""
        last = self.messages[-1]
        self.messages[-1] = {**last, "content": f"{last['content']}\n{note}"}

    def compact(self, keep_recent: int | None) -> None:
        if keep_recent is None:
            return
        results = [i for i, m in enumerate(self.messages) if m["role"] == "tool"]
        for i in results[: max(len(results) - keep_recent, 0)]:
            self.messages[i] = {**self.messages[i], "content": OMITTED}
