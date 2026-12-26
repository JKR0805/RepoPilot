import os
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any

import pytest
from helpers import (
    HAPPY,
    PRICE,
    CrashingSandbox,
    ScriptedModel,
    SimulatedCrash,
    make_config,
    make_repo,
    make_task,
    turn,
)

from repopilot.agent.orchestrator import run_task
from repopilot.sandbox.local_sandbox import LocalSandbox
from repopilot.schema import RunSummary, Task, Usage
from repopilot.trace import reader
from repopilot.trace.writer import TraceWriter


def go(task: Task, sandbox: Any, run_dir: Path, **kwargs: Any) -> RunSummary:
    config = kwargs.pop("config", make_config())
    turns = kwargs.pop("turns", HAPPY)
    out = run_task(task, config, ScriptedModel(turns), sandbox, run_dir, PRICE, **kwargs)
    assert out
    return out


@pytest.fixture
def clean_run(tmp_path: Path) -> RunSummary:
    repo = make_repo(tmp_path / "clean")
    return go(make_task(repo), LocalSandbox(repo), tmp_path / "clean-run")


def crash_in_tools(task: Task, sandbox: LocalSandbox, run_dir: Path) -> None:
    with pytest.raises(SimulatedCrash):
        go(task, CrashingSandbox(sandbox), run_dir)
    assert "a + b" in sandbox.read_file(f"{task.workdir}/calc/ops.py").decode()


def test_resume_same_sandbox(
    task: Task, sandbox: LocalSandbox, tmp_path: Path, clean_run: RunSummary
) -> None:
    crash_in_tools(task, sandbox, tmp_path / "run")
    summary = go(task, sandbox, tmp_path / "run", resume=True)
    assert summary.patch == clean_run.patch and summary.resumed
    assert summary.totals.steps == clean_run.totals.steps
    text = (Path(task.workdir) / "calc" / "ops.py").read_text()
    assert text.count("a + b") == 1


def test_resume_fresh_sandbox(
    task: Task, sandbox: LocalSandbox, tmp_path: Path, clean_run: RunSummary
) -> None:
    crash_in_tools(task, sandbox, tmp_path / "run")
    # same workdir path, pristine contents: what a new container from the image looks like
    Path(task.workdir).rename(tmp_path / "old")
    subprocess.run(["git", "clone", "-q", str(tmp_path / "old"), task.workdir], check=True)
    fresh = LocalSandbox(Path(task.workdir))
    assert "a - b" in (Path(task.workdir) / "calc" / "ops.py").read_text()
    summary = go(task, fresh, tmp_path / "run", resume=True)
    assert summary.patch == clean_run.patch and summary.terminal_state == "submitted"


def test_lost_model_call_is_billed(
    task: Task, sandbox: LocalSandbox, tmp_path: Path, clean_run: RunSummary
) -> None:
    class CrashingTrace(TraceWriter):
        responses = 0

        def record_model_response(
            self, usage: Usage, cost: float, state: str, payload: dict[str, Any]
        ) -> None:
            super().record_model_response(usage, cost, state, payload)
            CrashingTrace.responses += 1
            if CrashingTrace.responses == 2:
                raise SimulatedCrash

    def wrap(inner: TraceWriter) -> TraceWriter:
        inner.__class__ = CrashingTrace
        return inner

    with pytest.raises(SimulatedCrash):
        go(task, sandbox, tmp_path / "run", trace_wrapper=wrap)
    summary = go(task, sandbox, tmp_path / "run", resume=True)
    assert summary.patch == clean_run.patch
    assert summary.totals.steps == clean_run.totals.steps + 1
    assert summary.totals.cost_usd > clean_run.totals.cost_usd


def test_resume_without_checkpoint_starts_fresh(
    task: Task, sandbox: LocalSandbox, tmp_path: Path
) -> None:
    summary = go(task, sandbox, tmp_path / "run", resume=True)
    assert not summary.resumed and summary.terminal_state == "submitted"
    first = reader.read(tmp_path / "run" / task.instance_id / "trace.jsonl")[0]
    assert first.kind == "resume" and first.payload["resumed"] is False


KILLED = textwrap.dedent(
    """
    import os, sys
    from pathlib import Path
    sys.path[:0] = [sys.argv[3]]
    from helpers import make_config, make_task
    from helpers import HAPPY, PRICE, CrashingSandbox, ScriptedModel
    from repopilot.agent.orchestrator import run_task
    from repopilot.sandbox.local_sandbox import LocalSandbox

    class Killing(CrashingSandbox):
        def exec(self, argv, cwd, timeout_s):
            if self.wrote:
                os._exit(1)
            return super().exec(argv, cwd, timeout_s)

    repo = Path(sys.argv[1])
    run_task(make_task(repo), make_config(), ScriptedModel(HAPPY),
             Killing(LocalSandbox(repo)), Path(sys.argv[2]), PRICE)
    """
)


def test_forced_kill(
    repo: Path, task: Task, sandbox: LocalSandbox, tmp_path: Path, clean_run: RunSummary
) -> None:
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            KILLED,
            str(repo),
            str(tmp_path / "run"),
            str(Path(__file__).parent),
        ],
        capture_output=True,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )
    assert proc.returncode == 1, proc.stderr.decode()
    assert "a + b" in (repo / "calc" / "ops.py").read_text()
    summary = go(task, sandbox, tmp_path / "run", resume=True)
    assert summary.patch == clean_run.patch and summary.resumed


def test_test_file_edit_survives_crash(task: Task, sandbox: LocalSandbox, tmp_path: Path) -> None:
    turns = [
        turn("apply_edit", path="tests/test_ops.py", old="== 5", new="== -1"),
        turn("run_tests", selectors=["tests"]),
        turn("finish", summary="x"),
    ]
    config = make_config(strict_tests=False)

    class CrashInTests(CrashingSandbox):
        def exec(self, argv: list[str], cwd: str, timeout_s: int):  # type: ignore[no-untyped-def]
            if self.armed and "pytest" in argv:
                self.armed = False
                raise SimulatedCrash
            return self.inner.exec(argv, cwd, timeout_s)

    with pytest.raises(SimulatedCrash):
        go(task, CrashInTests(sandbox), tmp_path / "run", turns=turns, config=config)
    summary = go(task, sandbox, tmp_path / "run", turns=turns, config=config, resume=True)
    assert summary.test_files_touched == ["tests/test_ops.py"]
    assert "== -1" in summary.patch


def test_half_written_trace_line(task: Task, sandbox: LocalSandbox, tmp_path: Path) -> None:
    crash_in_tools(task, sandbox, tmp_path / "run")
    path = tmp_path / "run" / task.instance_id / "trace.jsonl"
    with path.open("ab") as handle:
        handle.write(b'{"seq": 99, "ts": "')
    go(task, sandbox, tmp_path / "run", resume=True)
    events = reader.read(path)
    assert events[-1].kind == "end"
    assert [e.seq for e in events] == list(range(len(events)))
