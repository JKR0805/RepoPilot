import subprocess
import sys
from pathlib import Path
from typing import Any

from repopilot.agent.budget import Price
from repopilot.errors import ModelError
from repopilot.sandbox.base import ExecResult, Sandbox
from repopilot.sandbox.local_sandbox import LocalSandbox
from repopilot.schema import (
    AgentConfig,
    Limits,
    ModelTurn,
    RunSummary,
    Task,
    ToolCall,
    ToolResult,
    Totals,
    Usage,
)
from repopilot.tools.diff import snapshot_tree
from repopilot.tools.registry import ToolRegistry

OPS = "def add(a, b):\n    return a - b\n"
TEST_OPS = "from calc.ops import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n"
ROOT = Path(__file__).resolve().parents[1]


def make_repo(root: Path) -> Path:
    (root / "calc").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "calc" / "__init__.py").write_text("")
    (root / "calc" / "ops.py").write_text(OPS)
    (root / "tests" / "test_ops.py").write_text(TEST_OPS)
    (root / "conftest.py").write_text("")
    (root / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "test@example.invalid")
    git("config", "user.name", "test")
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    return root.resolve()


def make_task(repo: Path, **overrides: object) -> Task:
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True
    ).stdout.strip()
    values: dict[str, object] = {
        "instance_id": "calc__add-1",
        "repo": "local/calc",
        "base_commit": head,
        "problem_statement": "add(2, 3) returns -1 instead of 5.",
        "image_ref": "local",
        "workdir": str(repo),
        "test_command": [sys.executable, "-m", "pytest", "-q"],
        "source": "custom",
    }
    values.update(overrides)
    return Task.model_validate(values)


def make_config(**overrides: object) -> AgentConfig:
    values: dict[str, object] = {
        "name": "test",
        "model_id": "scripted/model",
        "system_prompt_file": str(ROOT / "prompts" / "system_b1.md"),
        "use_plan": False,
        "use_review": False,
        "strict_tests": True,
        "prices_file": str(ROOT / "configs" / "prices.yaml"),
        "limits": Limits(),
    }
    values.update(overrides)
    return AgentConfig.model_validate(values)


class SpySandbox:
    def __init__(self, inner: Sandbox) -> None:
        self.inner = inner
        self.calls: list[list[str]] = []

    def exec(self, argv: list[str], cwd: str, timeout_s: int) -> ExecResult:
        self.calls.append(argv)
        return self.inner.exec(argv, cwd, timeout_s)

    def read_file(self, path: str) -> bytes:
        self.calls.append(["read_file", path])
        return self.inner.read_file(path)

    def write_file(self, path: str, data: bytes) -> None:
        self.calls.append(["write_file", path])
        self.inner.write_file(path, data)

    def close(self) -> None:
        self.inner.close()


class Tools:
    """Call tools on the fixture repository as the orchestrator would."""

    def __init__(self, sandbox: LocalSandbox, task: Task, **config: object) -> None:
        self.base = snapshot_tree(sandbox, task.workdir)
        self.spy = SpySandbox(sandbox)
        self.registry = ToolRegistry(self.spy, task, make_config(**config))
        self.edited: list[str] = []

    def __call__(self, tool: str, **arguments: Any) -> ToolResult:
        call = ToolCall(call_id="c1", tool=tool, arguments=arguments)
        result = self.registry.execute(call, self.base, self.edited)
        if tool == "apply_edit" and result.ok:
            self.edited = sorted({*self.edited, arguments["path"]})
        return result


class SimulatedCrash(BaseException):
    """Not caught by any node, so it ends the invoke."""


def turn(tool: str | None = None, text: str = "", **arguments: Any) -> ModelTurn:
    calls = [ToolCall(call_id=f"call_{tool}", tool=tool, arguments=arguments)] if tool else []
    return ModelTurn(text=text, tool_calls=calls, usage=Usage(input_tokens=1000, output_tokens=100))


class ScriptedModel:
    """Turn N is chosen by how many assistant messages exist, so a resume replays it."""

    model_id = "scripted/model"

    def __init__(self, turns: list[ModelTurn], review: str = "ACCEPT") -> None:
        self.turns = turns
        self.review = review
        self.reviewed: list[list[dict[str, Any]]] = []
        self.requests: list[list[dict[str, Any]]] = []
        self.must_call: list[str | None] = []

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        must_call: str | None = None,
        within_s: float | None = None,
    ) -> ModelTurn:
        if not tools:
            self.reviewed.append(messages)
            if self.review == "ERROR":
                raise ModelError("timed out")
            return turn(text=self.review)
        self.requests.append([dict(m) for m in messages])
        self.must_call.append(must_call)
        if must_call:
            return turn(must_call, summary="told to finish")
        done = sum(m["role"] == "assistant" for m in messages)
        if done >= len(self.turns):
            raise AssertionError("script exhausted")
        picked = self.turns[done]
        calls = [c.model_copy(update={"call_id": f"{c.call_id}_{done}"}) for c in picked.tool_calls]
        return picked.model_copy(update={"tool_calls": calls})


HAPPY = [
    turn("read_range", path="calc/ops.py"),
    turn("apply_edit", path="calc/ops.py", old="a - b", new="a + b"),
    turn("run_tests", selectors=["tests"]),
    turn("finish", summary="fixed"),
]


class CrashingSandbox(SpySandbox):
    """Crashes on the first command after a file write: the edit is on disk, not checkpointed."""

    def __init__(self, inner: Sandbox) -> None:
        super().__init__(inner)
        self.armed = True
        self.wrote = False

    def exec(self, argv: list[str], cwd: str, timeout_s: int) -> ExecResult:
        if self.armed and self.wrote:
            self.armed = False
            raise SimulatedCrash
        return super().exec(argv, cwd, timeout_s)

    def write_file(self, path: str, data: bytes) -> None:
        super().write_file(path, data)
        self.wrote = True


PRICE = Price(input_per_mtok=1.0, output_per_mtok=5.0, cached_input_per_mtok=0.1)


def make_summary(
    instance_id: str, patch: str = "", resolved: bool | None = None, cost: float = 0.0
) -> RunSummary:
    return RunSummary(
        instance_id=instance_id,
        config_name="cfg",
        model_id="m",
        terminal_state="submitted",
        patch=patch,
        files_changed=[],
        lines_added=0,
        lines_removed=0,
        test_files_touched=[],
        review_flags=[],
        totals=Totals(cost_usd=cost),
        resumed=False,
        resolved=resolved,
    )
