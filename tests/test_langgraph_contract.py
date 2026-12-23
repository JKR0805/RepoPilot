"""Behaviour of the installed LangGraph that the orchestrator relies on. No project code."""

import os
import sqlite3
import subprocess
import sys
import textwrap
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any, TypedDict

import pytest
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class State(TypedDict):
    log: list[str]
    messages: list[dict[str, Any]]


def saver_for(path: Path) -> SqliteSaver:
    saver = SqliteSaver(sqlite3.connect(path, check_same_thread=False))
    saver.setup()
    return saver


def config(thread: str = "t") -> dict[str, Any]:
    return {"configurable": {"thread_id": thread}}


def two_node_graph(path: Path, second: Any) -> Any:
    builder = StateGraph(State)
    builder.add_node("first", lambda s: {"log": [*s["log"], "first"]})
    builder.add_node("second", second)
    builder.add_edge(START, "first")
    builder.add_edge("first", "second")
    builder.add_edge("second", END)
    return builder.compile(checkpointer=saver_for(path))


class Boom(BaseException):
    pass


def test_crash_resumes_at_the_interrupted_node(tmp_path: Path) -> None:
    calls: list[str] = []

    def second(state: State) -> dict[str, Any]:
        calls.append("second")
        if len(calls) == 1:
            raise Boom
        return {"log": [*state["log"], "second"]}

    db = tmp_path / "c.sqlite"
    with pytest.raises(Boom):
        two_node_graph(db, second).invoke({"log": [], "messages": []}, config(), durability="sync")
    out = two_node_graph(db, second).invoke(None, config(), durability="sync")
    assert out["log"] == ["first", "second"]
    assert calls == ["second", "second"]


def test_checkpoints_survive_a_new_saver(tmp_path: Path) -> None:
    db = tmp_path / "c.sqlite"
    graph = two_node_graph(db, lambda s: {"log": [*s["log"], "second"]})
    graph.invoke({"log": [], "messages": []}, config(), durability="sync")
    again = two_node_graph(db, lambda s: {})
    assert again.get_state(config()).values["log"] == ["first", "second"]
    assert again.get_state(config()).next == ()


def test_interrupt_returns_the_resume_value(tmp_path: Path) -> None:
    db = tmp_path / "c.sqlite"

    def ask(state: State) -> dict[str, Any]:
        return {"log": [*state["log"], interrupt({"q": 1})]}

    graph = two_node_graph(db, ask)
    graph.invoke({"log": [], "messages": []}, config(), durability="sync")
    assert graph.get_state(config()).next == ("second",)
    out = two_node_graph(db, ask).invoke(Command(resume="accept"), config(), durability="sync")
    assert out["log"] == ["first", "accept"]


def test_plain_dict_messages_stay_dicts(tmp_path: Path) -> None:
    message = {"role": "assistant", "content": None, "tool_calls": [{"id": "1"}]}
    graph = two_node_graph(tmp_path / "c.sqlite", lambda s: {"messages": [message]})
    graph.invoke({"log": [], "messages": []}, config(), durability="sync")
    stored = graph.get_state(config()).values["messages"]
    assert stored == [message] and type(stored[0]) is dict


def test_recursion_limit_raises(tmp_path: Path) -> None:
    builder = StateGraph(State)
    builder.add_node("loop", lambda s: {})
    builder.add_edge(START, "loop")
    builder.add_edge("loop", "loop")
    graph = builder.compile(checkpointer=saver_for(tmp_path / "c.sqlite"))
    with pytest.raises(GraphRecursionError):
        graph.invoke(
            {"log": [], "messages": []}, {**config(), "recursion_limit": 5}, durability="sync"
        )


KILLED = textwrap.dedent(
    """
    import os, sys
    sys.path.insert(0, sys.argv[2])
    from pathlib import Path
    from test_langgraph_contract import config, two_node_graph

    def second(state):
        os._exit(1)

    two_node_graph(Path(sys.argv[1]), second).invoke(
        {"log": [], "messages": []}, config(sys.argv[3]), durability="sync")
    """
)


def _kill_and_resume(db: Path) -> None:
    thread = uuid.uuid4().hex
    proc = subprocess.run(
        [sys.executable, "-c", KILLED, str(db), str(Path(__file__).parent), thread],
        capture_output=True,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )
    assert proc.returncode == 1, proc.stderr.decode()
    graph = two_node_graph(db, lambda s: {"log": [*s["log"], "second"]})
    assert graph.invoke(None, config(thread), durability="sync")["log"] == ["first", "second"]


def test_forced_kill(tmp_path: Path) -> None:
    _kill_and_resume(tmp_path / "c.sqlite")


@pytest.fixture
def project_db() -> Iterator[Path]:
    """A database on the project's own filesystem (a Windows mount under WSL)."""
    path = Path(__file__).parent / f".contract-{uuid.uuid4().hex}.sqlite"
    yield path
    for suffix in ("", "-wal", "-shm"):
        path.with_name(path.name + suffix).unlink(missing_ok=True)


def test_forced_kill_on_project_filesystem(project_db: Path) -> None:
    _kill_and_resume(project_db)
