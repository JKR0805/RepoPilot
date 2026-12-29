"""Data contracts (BUILD_SPEC section 4)."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

TerminalState = Literal[
    "submitted",
    "gave_up",
    "step_limit",
    "token_limit",
    "cost_limit",
    "timeout",
    "sandbox_error",
    "model_error",
    "rejected",
]

TraceKind = Literal[
    "start",
    "model_request",
    "model_response",
    "tool_call",
    "tool_result",
    "state_change",
    "checkpoint",
    "review",
    "limit_hit",
    "notice",
    "error",
    "resume",
    "approval",
    "end",
]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Task(_Model):
    instance_id: str
    repo: str
    base_commit: str
    problem_statement: str
    image_ref: str
    workdir: str = "/testbed"
    test_command: list[str]
    source: Literal["swebench", "swebench_pro", "custom"]


class Limits(_Model):
    max_steps: int = 40
    max_input_tokens: int = 2_000_000
    max_cost_usd: float = 1.00
    max_wall_s: int = 1800
    tool_timeout_s: int = 120
    test_timeout_s: int = 600
    max_identical_calls: int = 3


class ToolCall(_Model):
    call_id: str
    tool: str
    arguments: dict[str, Any]


class ToolResult(_Model):
    call_id: str
    ok: bool
    output: str
    truncated: bool = False
    rejected_reason: str = ""
    duration_ms: int = 0
    exit_status: int | None = None


class Usage(_Model):
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0


class ModelTurn(_Model):
    text: str
    reasoning: str = ""
    tool_calls: list[ToolCall]
    usage: Usage


class Totals(_Model):
    steps: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    cost_usd: float = 0.0
    wall_s: float = 0.0


class TraceEvent(_Model):
    seq: int
    ts: str
    state: str
    kind: TraceKind
    payload: dict[str, Any]
    totals: Totals


class RunSummary(_Model):
    instance_id: str
    config_name: str
    model_id: str
    terminal_state: TerminalState
    patch: str
    files_changed: list[str]
    lines_added: int
    lines_removed: int
    test_files_touched: list[str]
    review_flags: list[str]
    totals: Totals
    resumed: bool
    resolved: bool | None = None
    failure_label: str = ""


class AgentConfig(_Model):
    name: str
    model_id: str
    system_prompt_file: str
    use_plan: bool
    use_review: bool
    strict_tests: bool
    limits: Limits = Field(default_factory=Limits)
    prices_file: str
    max_tool_output_chars: int = 8000
    # older tool results are blanked; None keeps them all
    keep_recent_results: int | None = Field(12, ge=0)
    # send the model its own earlier reasoning back
    keep_reasoning: bool = False
    # on the last step, make the model call finish if it has changed the code
    force_finish: bool = False
    # with use_plan: refuse edits until the model has called write_plan
    require_plan: bool = False
    # with use_review: rerun the model's tests with and without its change
    review_tests: bool = False
    # with use_review: a separate model call that sees only the issue and the change
    review_by_model: bool = False
    require_approval: bool = False


class Manifest(_Model):
    dataset_id: str
    dataset_revision: str
    instances_file: str
    instances_sha256: str
    sample_seed: int | None
    harness_version: str
    model_id: str
    prompt_hashes: dict[str, str]
    tool_schema_hash: str
    config: AgentConfig
    prices: dict[str, Any]
    code_commit: str
    host: dict[str, Any]
    langgraph_version: str
    checkpointer_version: str
