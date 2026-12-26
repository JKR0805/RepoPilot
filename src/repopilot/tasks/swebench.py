"""SWE-bench loading. Only non-gold fields leave this module.

swebench 5 datasets carry `image` and `eval_script` per row. `eval_script` embeds the
gold test patch and names the gold test files, so only the test *runner* is taken from
it, by matching a fixed list of known runners; an unknown one is refused.
"""

import shlex
from collections.abc import Mapping
from typing import Any

from repopilot.errors import ConfigError
from repopilot.schema import Task

_START = ">>>>> Start Test Output"
_END = ">>>>> End Test Output"

RUNNERS = (
    "pytest -rA -vv -o console_output_style=classic --tb=no",
    "pytest --no-header -rA",
    "pytest -rA",
    "./tests/runtests.py --verbosity 2 --settings=test_sqlite --parallel 1",
    "tox --current-env -epy39 -v --",
    "PYTHONWARNINGS='ignore::UserWarning,ignore::SyntaxWarning' bin/test -C --verbose",
)


def image_for(row: Mapping[str, Any]) -> str:
    image = row.get("image")
    if not image:
        raise ConfigError(f"{row.get('instance_id')}: dataset row has no image")
    return str(image)


def test_command_for(row: Mapping[str, Any]) -> list[str]:
    instance_id = row.get("instance_id")
    lines = str(row.get("eval_script", "")).split("\n")
    start = next((i for i, line in enumerate(lines) if _START in line), None)
    end = next((i for i, line in enumerate(lines) if _END in line), None)
    if start is None or end != start + 2:
        raise ConfigError(f"{instance_id}: unrecognised eval script")
    tokens = shlex.split(lines[start + 1])
    for runner in RUNNERS:
        prefix = shlex.split(runner)
        if tokens[: len(prefix)] == prefix:
            # the harness only needs pass or fail; the agent needs to see why a test failed
            prefix = ["--tb=short" if t == "--tb=no" else t for t in prefix]
            # an assignment is shell syntax; `env` gives it the same meaning in argv form
            return ["env", *prefix] if "=" in prefix[0] else prefix
    # deliberately not echoing the command: it names gold test files
    raise ConfigError(f"{instance_id}: unknown test runner")


def task_from_row(row: Mapping[str, Any]) -> Task:
    return Task(
        instance_id=row["instance_id"],
        repo=row["repo"],
        base_commit=row["base_commit"],
        problem_statement=row["problem_statement"],
        image_ref=image_for(row),
        test_command=test_command_for(row),
        source="swebench",
    )


def load_rows(dataset_id: str, split: str, revision: str) -> list[dict[str, Any]]:
    from datasets import load_dataset

    return [dict(row) for row in load_dataset(dataset_id, split=split, revision=revision)]


def load_tasks(dataset_id: str, split: str, revision: str, instance_ids: list[str]) -> list[Task]:
    rows = {row["instance_id"]: row for row in load_rows(dataset_id, split, revision)}
    missing = [i for i in instance_ids if i not in rows]
    if missing:
        raise ConfigError(f"not in {dataset_id}/{split}: {', '.join(missing[:5])}")
    return [task_from_row(rows[i]) for i in instance_ids]
