from pathlib import Path
from typing import Any

import pytest
from helpers import (
    HAPPY,
    PRICE,
    ScriptedModel,
    make_config,
)

from repopilot.agent.orchestrator import run_task
from repopilot.sandbox.local_sandbox import LocalSandbox
from repopilot.schema import Task
from repopilot.tasks import swebench

GOLD = ["patch", "test_patch", "FAIL_TO_PASS", "PASS_TO_PASS", "hints_text", "eval_script"]


def test_gold_fields_reach_nothing(
    monkeypatch: pytest.MonkeyPatch, task: Task, sandbox: LocalSandbox, tmp_path: Path
) -> None:
    row: dict[str, Any] = {
        "instance_id": task.instance_id,
        "repo": task.repo,
        "base_commit": task.base_commit,
        "problem_statement": task.problem_statement,
        "image": "some/image",
        **{name: f"SENTINEL_{name}" for name in GOLD},
    }
    row["eval_script"] = (
        "echo SENTINEL_eval_script\n: '>>>>> Start Test Output'\n"
        "pytest -rA SENTINEL_gold_test.py\n: '>>>>> End Test Output'\n"
    )
    monkeypatch.setattr(swebench, "load_rows", lambda *args: [row])
    (loaded,) = swebench.load_tasks("d", "test", "r", [task.instance_id])
    assert "SENTINEL" not in loaded.model_dump_json()

    local = loaded.model_copy(update={"workdir": task.workdir, "test_command": task.test_command})
    model = ScriptedModel(HAPPY)
    run_task(local, make_config(), model, sandbox, tmp_path / "run", PRICE)
    assert "SENTINEL" not in str(model.requests)
    assert "SENTINEL" not in (tmp_path / "run" / task.instance_id / "trace.jsonl").read_text()
