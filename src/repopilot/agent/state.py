"""Graph state: JSON-serialisable values only. No sandbox, client, writer or key."""

from typing import Any, Literal, TypedDict

from repopilot.schema import TerminalState

Phase = Literal["inspect", "plan", "edit", "test", "revise"]


class GraphState(TypedDict):
    messages: list[dict[str, Any]]
    phase: Phase
    pending_calls: list[dict[str, Any]]
    nudges: int
    last_call_key: str
    identical_run: int
    finish_requested: bool
    review_done: bool
    review_flags: list[str]
    plan: dict[str, Any] | None
    tests_run: list[str]
    files_read: list[str]
    test_files_touched: list[str]
    edited_files: list[str]
    workspace_patch: str
    edits: int
    base_tree: str
    terminal: TerminalState | None
    summary: dict[str, Any] | None


def initial_state() -> GraphState:
    return GraphState(
        messages=[],
        phase="inspect",
        pending_calls=[],
        nudges=0,
        last_call_key="",
        identical_run=0,
        finish_requested=False,
        review_done=False,
        review_flags=[],
        plan=None,
        tests_run=[],
        files_read=[],
        test_files_touched=[],
        edited_files=[],
        workspace_patch="",
        edits=0,
        base_tree="",
        terminal=None,
        summary=None,
    )
