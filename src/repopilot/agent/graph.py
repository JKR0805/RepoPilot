"""The LangGraph wiring. Routing functions read only state (and fixed config)."""

import sqlite3
from pathlib import Path
from typing import Any

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from repopilot.agent import nodes
from repopilot.agent.nodes import Deps
from repopilot.agent.state import GraphState
from repopilot.schema import AgentConfig


def open_saver(path: Path) -> tuple[SqliteSaver, sqlite3.Connection]:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, check_same_thread=False)
    saver = SqliteSaver(connection)
    saver.setup()
    return saver, connection


def approval(state: GraphState, deps: Deps) -> dict[str, Any]:
    # no side effects before interrupt(): this node re-runs from the top on resume
    decision = interrupt({"patch": state["workspace_patch"], "flags": state["review_flags"]})
    deps.trace.emit("approval", state["phase"], {"decision": decision})
    return {} if decision == "accept" else {"terminal": "rejected"}


def build_graph(deps: Deps, checkpointer: SqliteSaver) -> Any:
    config: AgentConfig = deps.config
    builder = StateGraph(GraphState)

    def bind(node: nodes.Node) -> Any:
        return lambda state: node(state, deps)

    for name, node in [
        ("setup", nodes.setup),
        ("check_limits", nodes.check_limits),
        ("call_model", nodes.call_model),
        ("execute_tools", nodes.execute_tools),
        ("review", nodes.review),
        ("approval", approval),
        ("finalize", nodes.finalize),
    ]:
        builder.add_node(name, bind(node))

    def wrap_up() -> str:
        return "approval" if config.require_approval else "finalize"

    def after_limits(state: GraphState) -> str:
        return "finalize" if state["terminal"] else "call_model"

    def after_model(state: GraphState) -> str:
        if state["terminal"]:
            return "finalize"
        return "execute_tools" if state["pending_calls"] else "check_limits"

    def after_tools(state: GraphState) -> str:
        if state["terminal"]:
            return "finalize"
        if state["finish_requested"]:
            return "review" if config.use_review and not state["review_done"] else wrap_up()
        return "check_limits"

    def after_review(state: GraphState) -> str:
        if state["terminal"]:
            return "finalize"
        return wrap_up() if state["finish_requested"] else "check_limits"

    builder.add_edge(START, "setup")
    builder.add_edge("setup", "check_limits")
    builder.add_conditional_edges("check_limits", after_limits, ["finalize", "call_model"])
    builder.add_conditional_edges(
        "call_model", after_model, ["finalize", "check_limits", "execute_tools"]
    )
    builder.add_conditional_edges(
        "execute_tools", after_tools, ["finalize", "review", "approval", "check_limits"]
    )
    builder.add_conditional_edges("review", after_review, ["finalize", "approval", "check_limits"])
    builder.add_edge("approval", "finalize")
    builder.add_edge("finalize", END)
    return builder.compile(checkpointer=checkpointer)
