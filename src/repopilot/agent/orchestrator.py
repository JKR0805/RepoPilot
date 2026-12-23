"""run_task: fresh run, crash resume and approval resume."""

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal, cast

from repopilot.agent.budget import Budget, Price
from repopilot.agent.model import Model
from repopilot.agent.state import GraphState, initial_state
from repopilot.errors import ConfigError, SandboxError
from repopilot.sandbox.base import Sandbox
from repopilot.schema import AgentConfig, RunSummary, Task, TerminalState
from repopilot.settings import disable_langsmith
from repopilot.tools.diff import restore_workspace
from repopilot.tools.registry import ToolRegistry
from repopilot.trace.writer import TraceWriter

Decision = Literal["accept", "reject"]
AWAITING = "awaiting_approval"
_SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.\-]{0,200}")


def instance_dir(run_dir: Path, instance_id: str) -> Path:
    if not _SAFE_ID.fullmatch(instance_id):
        raise ConfigError(f"unsafe instance id: {instance_id!r}")
    return run_dir / instance_id


def write_summary(run_dir: Path, summary: RunSummary) -> None:
    folder = instance_dir(run_dir, summary.instance_id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "patch.diff").write_bytes(summary.patch.encode("utf-8"))
    partial_file = folder / "summary.json.tmp"
    partial_file.write_text(summary.model_dump_json(indent=2), encoding="utf-8")
    partial_file.replace(folder / "summary.json")
    (folder / AWAITING).unlink(missing_ok=True)


def run_task(
    task: Task,
    config: AgentConfig,
    model: Model,
    sandbox: Sandbox,
    run_dir: Path,
    price: Price,
    *,
    resume: bool = False,
    decision: Decision | None = None,
    trace_wrapper: Callable[[TraceWriter], TraceWriter] | None = None,
) -> RunSummary | None:
    """Return the summary, or None if the run is paused waiting for approval."""
    disable_langsmith()
    # imported here so the tracing variables are set before LangGraph loads
    from langgraph.errors import GraphRecursionError
    from langgraph.types import Command

    from repopilot.agent import graph, nodes

    folder = instance_dir(run_dir, task.instance_id)
    saver, connection = graph.open_saver(run_dir / "checkpoints.sqlite")
    try:
        run_config: Any = {
            "configurable": {"thread_id": task.instance_id},
            "recursion_limit": 4 * config.limits.max_steps + 20,
        }
        has_state = saver.get_tuple(run_config) is not None
        if decision and not has_state:
            raise ConfigError(f"{task.instance_id} has no paused run to approve")
        if has_state and not (resume or decision):
            raise ConfigError(
                f"{task.instance_id} already has a run in {run_dir}; use --resume or a new --out"
            )
        trace_path = folder / "trace.jsonl"
        trace = TraceWriter.reopen(trace_path) if resume or decision else TraceWriter(trace_path)
        if trace_wrapper:
            trace = trace_wrapper(trace)
        deps = nodes.Deps(
            task=task,
            config=config,
            model=model,
            sandbox=sandbox,
            registry=ToolRegistry(sandbox, task, config),
            trace=trace,
            budget=Budget(config.limits, price),
        )
        compiled = graph.build_graph(deps, saver)

        graph_input: Any = initial_state()
        if has_state:
            values: GraphState = compiled.get_state(run_config).values
            if values.get("summary"):
                summary = RunSummary.model_validate(values["summary"])
                write_summary(run_dir, summary)
                return summary
            deps.resumed = not decision or _was_resumed(trace_path)
            if not decision:
                trace.emit("resume", values.get("phase", "inspect"), {"resumed": True})
            graph_input = Command(resume=decision) if decision else None
            if values.get("base_tree"):
                try:
                    restore_workspace(
                        sandbox, task.workdir, values["base_tree"], values["workspace_patch"]
                    )
                except SandboxError as exc:
                    trace.emit("error", values["phase"], {"error": "restore", "detail": str(exc)})
                    update = nodes.finalize(_ended(values, "sandbox_error"), deps)
                    summary = RunSummary.model_validate(update["summary"])
                    write_summary(run_dir, summary)
                    return summary
        elif resume:
            trace.emit(
                "resume", "inspect", {"resumed": False, "note": "no checkpoint; fresh start"}
            )

        try:
            compiled.invoke(graph_input, run_config, durability="sync")
        except GraphRecursionError as exc:
            # Budget should always end a run first; this is the backstop
            trace.emit("error", "finalize", {"error": "recursion_limit", "detail": str(exc)})
            deps.recursion_backstop = True
            values = compiled.get_state(run_config).values
            update = nodes.finalize(_ended(values, "step_limit"), deps)
            summary = RunSummary.model_validate(update["summary"])
            write_summary(run_dir, summary)
            return summary

        snapshot = compiled.get_state(run_config)
        if not snapshot.values.get("summary"):
            if snapshot.next != ("approval",):
                raise RuntimeError(f"graph stopped before finalize, next={snapshot.next}")
            (folder / AWAITING).write_text("", encoding="utf-8")
            return None
        summary = RunSummary.model_validate(snapshot.values["summary"])
        write_summary(run_dir, summary)
        return summary
    finally:
        connection.close()


def _ended(values: Any, terminal: TerminalState) -> GraphState:
    return cast(GraphState, {**values, "terminal": terminal})


def _was_resumed(trace_path: Path) -> bool:
    from repopilot.trace import reader

    return any(e.kind == "resume" and e.payload.get("resumed") for e in reader.read(trace_path))
