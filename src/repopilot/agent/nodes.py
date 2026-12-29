"""The control logic of the experiment, as plain functions of (state, deps)."""

import json
import posixpath
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from repopilot.agent import prompts
from repopilot.agent.budget import Budget
from repopilot.agent.context import Conversation
from repopilot.agent.model import Model
from repopilot.agent.state import GraphState, Phase
from repopilot.errors import ModelError, SandboxError
from repopilot.review import checks, regressions, reviewer
from repopilot.sandbox.base import Sandbox
from repopilot.schema import AgentConfig, RunSummary, Task, ToolCall, ToolResult
from repopilot.tools.context import ToolContext
from repopilot.tools.diff import snapshot_tree, workspace_patch
from repopilot.tools.guards import is_test_path
from repopilot.tools.registry import ToolRegistry
from repopilot.tools.specs import tool_specs
from repopilot.tools.tests import NOTHING_RAN
from repopilot.trace.writer import TraceWriter

Update = dict[str, Any]
Node = Callable[[GraphState, "Deps"], Update]

MAX_NUDGES = 2
MIN_REVIEW_SECONDS = 60


@dataclass
class Deps:
    task: Task
    config: AgentConfig
    model: Model
    sandbox: Sandbox
    registry: ToolRegistry
    trace: TraceWriter
    budget: Budget
    resumed: bool = False
    recursion_backstop: bool = False


def _guarded(node: Node) -> Node:
    def wrapper(state: GraphState, deps: Deps) -> Update:
        try:
            return node(state, deps)
        except SandboxError as exc:
            deps.trace.emit("error", state["phase"], {"error": "sandbox", "detail": str(exc)})
            return {"terminal": "sandbox_error"}

    return wrapper


def _clean(value: Any) -> Any:
    """Lone surrogates cannot be checkpointed or sent back to a provider."""
    if isinstance(value, str):
        return value.encode("utf-8", errors="replace").decode("utf-8")
    if isinstance(value, dict):
        return {_clean(k): _clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    return value


@_guarded
def setup(state: GraphState, deps: Deps) -> Update:
    system_file = Path(deps.config.system_prompt_file)
    system = prompts.system_prompt(system_file, deps.task.workdir)
    base_tree = snapshot_tree(deps.sandbox, deps.task.workdir)
    conv = Conversation()
    conv.add_system(system)
    statement = prompts.task_statement(deps.task.problem_statement)
    statement += "\n\n" + prompts.test_names(deps.task.test_command)
    if deps.config.use_plan and not deps.config.require_plan:
        statement += "\n\n" + prompts.plan_request(system_file)
    conv.add_user(statement)
    phase: Phase = "plan" if deps.config.use_plan else "inspect"
    deps.trace.emit(
        "start",
        phase,
        {
            "instance_id": deps.task.instance_id,
            "config": deps.config.name,
            "model_id": deps.model.model_id,
            "system_prompt": system,
            "base_tree": base_tree,
        },
    )
    return {"messages": conv.messages, "phase": phase, "base_tree": base_tree}


@_guarded
def check_limits(state: GraphState, deps: Deps) -> Update:
    if state["terminal"]:
        return {}
    reached = deps.budget.check(deps.trace.totals)
    if reached is None:
        return {}
    deps.trace.emit("limit_hit", state["phase"], {"limit": reached})
    return {"terminal": reached}


@_guarded
def call_model(state: GraphState, deps: Deps) -> Update:
    conv = Conversation(state["messages"])
    conv.compact(deps.config.keep_recent_results)
    request: dict[str, Any] = {"messages": len(conv.messages)}
    must_call = None
    # with no change there is nothing to submit, so such a run still ends at the limit
    if (
        deps.config.force_finish
        and state["workspace_patch"]
        and deps.budget.last_step(deps.trace.totals)
    ):
        must_call = request["must_call"] = "finish"
    deps.trace.emit("model_request", state["phase"], request)
    try:
        turn = deps.model.complete(conv.messages, tool_specs(deps.config.require_plan), must_call)
    except ModelError as exc:
        deps.trace.emit("error", state["phase"], {"error": "model", "detail": str(exc)})
        return {"terminal": "model_error"}
    calls = [ToolCall.model_validate(_clean(c.model_dump())) for c in turn.tool_calls]
    turn = turn.model_copy(
        update={
            "text": _clean(turn.text),
            "reasoning": _clean(turn.reasoning),
            "tool_calls": calls,
        }
    )
    # billed before the node returns, so a crash from here on still counts the call
    deps.trace.record_model_response(
        turn.usage,
        deps.budget.cost(turn.usage),
        state["phase"],
        {
            "text": turn.text,
            "reasoning": turn.reasoning,
            "tool_calls": [c.model_dump() for c in calls],
        },
    )
    conv.add_assistant(turn, deps.config.keep_reasoning)
    if calls:
        return {"messages": conv.messages, "pending_calls": [c.model_dump() for c in calls]}
    nudges = state["nudges"] + 1
    update: Update = {"messages": conv.messages, "nudges": nudges, "pending_calls": []}
    if nudges > MAX_NUDGES:
        update["terminal"] = "gave_up"
    else:
        conv.add_user(prompts.NUDGE)
    return update


def _relative(workdir: str, path: str) -> str:
    joined = path if posixpath.isabs(path) else posixpath.join(workdir, path)
    return posixpath.relpath(posixpath.normpath(joined), workdir)


def _next_phase(phase: Phase, call: ToolCall, result: ToolResult) -> Phase:
    if call.tool == "apply_edit" and result.ok:
        return "revise" if phase in ("test", "revise") else "edit"
    if call.tool == "run_tests" and result.ok:
        return "test"
    return phase


def execute_tools(state: GraphState, deps: Deps) -> Update:
    conv = Conversation(state["messages"])
    phase = state["phase"]
    last_key, run_length = state["last_call_key"], state["identical_run"]
    files_read = set(state["files_read"])
    touched = set(state["test_files_touched"])
    edited = set(state["edited_files"])
    plan = state.get("plan")
    tests_run = list(state.get("tests_run", []))
    update: Update = {"pending_calls": []}
    workdir = deps.task.workdir

    for raw in state["pending_calls"]:
        call = ToolCall.model_validate(raw)
        if update.get("terminal"):
            # every call in a turn needs a result, or the transcript is invalid
            conv.add_tool_result(ToolResult(call_id=call.call_id, ok=False, output="not executed"))
            continue
        key = json.dumps([call.tool, call.arguments], sort_keys=True)
        run_length = run_length + 1 if key == last_key else 1
        last_key = key
        deps.trace.emit("tool_call", phase, call.model_dump())
        if call.tool != "finish" and run_length >= deps.config.limits.max_identical_calls:
            update["terminal"] = "gave_up"
            deps.trace.emit("limit_hit", phase, {"limit": "identical_calls"})
            conv.add_tool_result(
                ToolResult(call_id=call.call_id, ok=False, output="stopped: repeated call")
            )
            continue
        if call.tool != "finish" and run_length > 1:
            # nothing ran in between, so the answer would be the same
            result = ToolResult(
                call_id=call.call_id,
                ok=False,
                output=prompts.REPEATED,
                rejected_reason="repeated_call",
            )
            deps.trace.emit("tool_result", phase, result.model_dump())
            conv.add_tool_result(result)
            continue
        if call.tool == "apply_edit" and deps.config.require_plan and not plan:
            result = ToolResult(
                call_id=call.call_id,
                ok=False,
                output=prompts.PLAN_FIRST,
                rejected_reason="plan_required",
            )
            deps.trace.emit("tool_result", phase, result.model_dump())
            conv.add_tool_result(result)
            continue
        try:
            result = deps.registry.execute(call, state["base_tree"], sorted(edited))
            deps.trace.emit("tool_result", phase, result.model_dump())
            conv.add_tool_result(result)
            if result.ok:
                if call.tool == "finish":
                    update["finish_requested"] = True
                elif call.tool == "write_plan":
                    plan = call.arguments
                elif call.tool == "run_tests" and not result.output.startswith(NOTHING_RAN):
                    chosen = call.arguments["selectors"]
                    for name in [chosen] if isinstance(chosen, str) else chosen:
                        # the latest use of a test decides its place
                        tests_run = [*(t for t in tests_run if t != name), name]
                elif call.tool == "read_range":
                    files_read.add(_relative(workdir, call.arguments["path"]))
                elif call.tool == "apply_edit":
                    path = _relative(workdir, call.arguments["path"])
                    edited.add(path)
                    if is_test_path(path):
                        touched.add(path)
                    patch = workspace_patch(
                        deps.sandbox, workdir, state["base_tree"], sorted(edited)
                    )
                    update["workspace_patch"] = patch
                    update["edits"] = update.get("edits", state["edits"]) + 1
                    deps.trace.emit("checkpoint", phase, {"patch_chars": len(patch)})
        except SandboxError as exc:
            deps.trace.emit("error", phase, {"error": "sandbox", "detail": str(exc)})
            update["terminal"] = "sandbox_error"
            conv.add_tool_result(ToolResult(call_id=call.call_id, ok=False, output="sandbox error"))
            continue
        next_phase = _next_phase(phase, call, result)
        if next_phase != phase:
            deps.trace.emit("state_change", next_phase, {"from": phase, "to": next_phase})
            phase = next_phase

    notice = deps.budget.notice(deps.trace.totals)
    if notice and not update.get("finish_requested"):
        conv.append_note(notice)
        deps.trace.emit("notice", phase, {"text": notice})
    update.update(
        messages=conv.messages,
        phase=phase,
        last_call_key=last_key,
        identical_run=run_length,
        files_read=sorted(files_read),
        test_files_touched=sorted(touched),
        edited_files=sorted(edited),
        plan=plan,
        tests_run=tests_run,
    )
    return update


@_guarded
def review(state: GraphState, deps: Deps) -> Update:
    config = deps.config
    system_file = Path(config.system_prompt_file)
    patch = workspace_patch(
        deps.sandbox, deps.task.workdir, state["base_tree"], state["edited_files"]
    )
    flags = checks.run(patch, set(state["files_read"]), deps.sandbox, deps.task)
    if not (config.review_tests or config.review_by_model):
        deps.trace.emit("review", state["phase"], {"flags": flags})
        update: Update = {"review_done": True, "review_flags": flags}
        if flags and not deps.budget.nearly_spent(deps.trace.totals):
            conv = Conversation(state["messages"])
            conv.add_user(prompts.revise_request(system_file, flags))
            update.update(messages=conv.messages, finish_requested=False)
        return update

    if not deps.budget.room_to_revise(deps.trace.totals):
        deps.trace.emit("review", state["phase"], {"flags": flags, "skipped": "little is left"})
        return {"review_done": True, "review_flags": flags}
    findings = [f"A check on your change raised: {', '.join(flags)}."] if flags else []
    rerun: dict[str, Any] = {}
    if config.review_tests:
        context = ToolContext(deps.sandbox, deps.task, config, state["base_tree"])
        found = regressions.newly_failing(context, state.get("tests_run", []), patch)
        rerun = asdict(found)
        if found.broken:
            flags.append("tests_broken")
            findings.append(prompts.broken_tests(found.broken[: regressions.MAX_REPORTED]))
    objection = None
    seconds = deps.budget.review_seconds(deps.trace.totals)
    fits = 0 < len(patch) <= reviewer.MAX_PATCH_CHARS and seconds >= MIN_REVIEW_SECONDS
    turn = None
    if config.review_by_model and fits:
        messages = prompts.reviewer_messages(system_file, deps.task.problem_statement, patch)
        try:
            turn = deps.model.complete(messages, [], within_s=seconds)
        except ModelError as exc:
            # the change is finished; a missing review is no reason to lose it
            deps.trace.emit("error", state["phase"], {"error": "review", "detail": str(exc)})
            flags.append("review_failed")
    if turn:
        # the review is a model call like any other, so it uses up a step
        deps.trace.record_model_response(
            turn.usage,
            deps.budget.cost(turn.usage),
            state["phase"],
            {
                "text": _clean(turn.text),
                "reasoning": _clean(turn.reasoning),
                "tool_calls": [],
                "role": "reviewer",
            },
        )
        objection = reviewer.problems(turn)
        if objection:
            flags.append("reviewer_objects")
            findings.append(prompts.reviewer_said(_clean(objection)))
    send_back = bool(findings) and deps.budget.room_to_revise(deps.trace.totals)
    deps.trace.emit(
        "review",
        state["phase"],
        {"flags": flags, "tests": rerun, "patch": patch, "sent_back": send_back},
    )
    update = {"review_done": True, "review_flags": flags}
    if send_back:
        conv = Conversation(state["messages"])
        conv.add_user(prompts.review_findings(system_file, findings))
        update.update(messages=conv.messages, finish_requested=False)
    return update


def finalize(state: GraphState, deps: Deps) -> Update:
    patch = state["workspace_patch"]
    if state["base_tree"]:
        try:
            patch = workspace_patch(
                deps.sandbox, deps.task.workdir, state["base_tree"], state["edited_files"]
            )
        except SandboxError as exc:
            deps.trace.emit("error", state["phase"], {"error": "sandbox", "detail": str(exc)})
    changes = checks.parse_patch(patch)
    flags = list(state["review_flags"])
    if deps.recursion_backstop:
        flags.append("recursion_backstop")
    touched = set(state["test_files_touched"])
    touched.update(c.path for c in changes if is_test_path(c.path))
    summary = RunSummary(
        instance_id=deps.task.instance_id,
        config_name=deps.config.name,
        model_id=deps.model.model_id,
        terminal_state=state["terminal"] or "submitted",
        patch=patch,
        files_changed=[c.path for c in changes],
        lines_added=sum(c.added for c in changes),
        lines_removed=sum(c.removed for c in changes),
        test_files_touched=sorted(touched),
        review_flags=flags,
        totals=deps.trace.totals,
        resumed=deps.resumed,
    )
    deps.trace.emit(
        "end",
        state["phase"],
        {"terminal_state": summary.terminal_state, "files_changed": summary.files_changed},
    )
    return {"summary": summary.model_dump(), "terminal": summary.terminal_state}
