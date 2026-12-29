"""Validate and dispatch tool calls. Stateless: resumable state lives in the graph."""

import time
from collections.abc import Callable
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from repopilot.errors import GuardError
from repopilot.sandbox.base import Sandbox
from repopilot.schema import AgentConfig, Task, ToolCall, ToolResult
from repopilot.tools import diff, edit, fs, script, search, tests
from repopilot.tools.context import Outcome, ToolContext
from repopilot.tools.guards import truncate


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class _ListFiles(_Args):
    path: str = "."
    depth: int = Field(2, ge=1, le=4)


class _SearchText(_Args):
    pattern: str = Field(min_length=1, max_length=200)
    path: str = "."
    fixed: bool = True
    # grep matches this against the file name, so a pattern with a slash would match nothing
    include: str | None = Field(None, pattern=r"^[^/\x00]{1,100}$")


class _FindSymbol(_Args):
    name: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,99}$")


class _ReadRange(_Args):
    path: str
    start: int = Field(1, ge=1)
    end: int | None = Field(None, ge=1)


class _ApplyEdit(_Args):
    path: str
    old: str
    new: str


class _RunTests(_Args):
    selectors: Annotated[list[str], Field(max_length=10)] = []

    @field_validator("selectors", mode="before")
    @classmethod
    def _one_string_is_one_selector(cls, value: Any) -> Any:
        # "[a, b]" is a list written as text: leave it, so that it is refused as not a list
        if isinstance(value, str) and not value.lstrip().startswith("["):
            return [value]
        return value


class _RunPython(_Args):
    code: str = Field(min_length=1, max_length=20_000)


class _NoArgs(_Args):
    pass


class _WritePlan(_Args):
    cause: str = Field(min_length=1)
    change: str = Field(min_length=1)
    other_cases: str = Field(min_length=1)
    checks: str = Field(min_length=1)


class _Finish(_Args):
    summary: str


_Handler = Callable[[ToolContext, Any, list[str]], Outcome]

_TOOLS: dict[str, tuple[type[_Args], _Handler]] = {
    "write_plan": (_WritePlan, lambda c, a, e: Outcome("plan recorded; you can edit now")),
    "list_files": (_ListFiles, lambda c, a, e: fs.list_files(c, a.path, a.depth)),
    "search_text": (
        _SearchText,
        lambda c, a, e: search.search_text(c, a.pattern, a.path, a.fixed, a.include),
    ),
    "find_symbol": (_FindSymbol, lambda c, a, e: search.find_symbol(c, a.name)),
    "read_range": (_ReadRange, lambda c, a, e: fs.read_range(c, a.path, a.start, a.end)),
    "apply_edit": (_ApplyEdit, lambda c, a, e: edit.apply_edit(c, a.path, a.old, a.new)),
    "run_tests": (_RunTests, lambda c, a, e: tests.run_tests(c, a.selectors)),
    "run_python": (_RunPython, lambda c, a, e: script.run_python(c, a.code)),
    "show_diff": (_NoArgs, lambda c, a, e: diff.show_diff(c, e)),
    "finish": (_Finish, lambda c, a, e: Outcome("ok")),
}


class ToolRegistry:
    def __init__(self, sandbox: Sandbox, task: Task, config: AgentConfig) -> None:
        self.sandbox = sandbox
        self.task = task
        self.config = config

    def execute(
        self, call: ToolCall, base_tree: str = "HEAD", edited: list[str] | None = None
    ) -> ToolResult:
        start = time.monotonic()
        entry = _TOOLS.get(call.tool)
        if entry is None or (call.tool == "write_plan" and not self.config.require_plan):
            return self._rejected(call, "unknown_tool", f"no tool named {call.tool[:80]!r}")
        model, handler = entry
        try:
            args = model.model_validate(call.arguments)
        except ValidationError as exc:
            problems = "; ".join(
                f"{'.'.join(map(str, e['loc'])) or 'arguments'}: {e['msg']}" for e in exc.errors()
            )
            return self._rejected(call, f"invalid_arguments: {problems[:300]}", "")
        context = ToolContext(self.sandbox, self.task, self.config, base_tree)
        try:
            outcome = handler(context, args, edited or [])
        except GuardError as exc:
            return self._rejected(call, exc.code, exc.detail, start)
        output, cut = truncate(outcome.output, self.config.max_tool_output_chars)
        return ToolResult(
            call_id=call.call_id,
            ok=True,
            output=output,
            truncated=cut,
            exit_status=outcome.exit_status,
            duration_ms=int((time.monotonic() - start) * 1000),
        )

    def _rejected(
        self, call: ToolCall, reason: str, detail: str, start: float | None = None
    ) -> ToolResult:
        text = f"refused: {reason}" + (f" ({detail})" if detail else "")
        return ToolResult(
            call_id=call.call_id,
            ok=False,
            output=truncate(text, self.config.max_tool_output_chars)[0],
            rejected_reason=reason,
            duration_ms=int((time.monotonic() - start) * 1000) if start else 0,
        )
