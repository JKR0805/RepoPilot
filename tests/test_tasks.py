import collections
import shlex
from pathlib import Path

import pytest

from repopilot.errors import ConfigError
from repopilot.tasks import swebench
from repopilot.tasks.custom import load_custom
from repopilot.tasks.sample import read_instances, stratified_sample, write_instances

ROWS = [{"instance_id": f"i{n:03}", "difficulty": "easy" if n < 60 else "hard"} for n in range(100)]


def test_sample_reproducible_proportional_sorted() -> None:
    first = stratified_sample(ROWS, 10, seed=7)
    assert first == stratified_sample(list(reversed(ROWS)), 10, seed=7) == sorted(first)
    assert first != stratified_sample(ROWS, 10, seed=8)
    assert collections.Counter(i < "i060" for i in first) == {True: 6, False: 4}


def test_largest_remainder_fills_n() -> None:
    rows = [{"instance_id": f"{g}{i}", "difficulty": g} for g in "abc" for i in range(3)]
    assert len(stratified_sample(rows, 5, seed=1)) == 5


def test_instance_file_round_trip(tmp_path: Path) -> None:
    digest = write_instances(tmp_path / "x.txt", ["b", "c"], {"dataset": "d", "revision": "r"})
    loaded = read_instances(tmp_path / "x.txt")
    assert (loaded.ids, loaded.require("revision"), loaded.sha256) == (["b", "c"], "r", digest)
    with pytest.raises(ConfigError):
        loaded.require("split")


def script(command: str) -> str:
    return f"#!/bin/bash\n: '>>>>> Start Test Output'\n{command}\n: '>>>>> End Test Output'\n"


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("pytest -rA tests/test_gold.py", ["pytest", "-rA"]),
        (
            "./tests/runtests.py --verbosity 2 --settings=test_sqlite --parallel 1 gold.tests",
            shlex.split("./tests/runtests.py --verbosity 2 --settings=test_sqlite --parallel 1"),
        ),
        (
            "pytest -rA -vv -o console_output_style=classic --tb=no gold.py",
            shlex.split("pytest -rA -vv -o console_output_style=classic --tb=short"),
        ),
        (
            "PYTHONWARNINGS='ignore::UserWarning,ignore::SyntaxWarning' bin/test -C --verbose g.py",
            [
                "env",
                "PYTHONWARNINGS=ignore::UserWarning,ignore::SyntaxWarning",
                "bin/test",
                "-C",
                "--verbose",
            ],
        ),
    ],
)
def test_runner_drops_gold_targets(command: str, expected: list[str]) -> None:
    assert swebench.test_command_for({"eval_script": script(command)}) == expected


def test_unknown_runner_refused_without_echo() -> None:
    with pytest.raises(ConfigError) as err:
        swebench.test_command_for({"eval_script": script("nose SECRET_TEST")})
    assert "SECRET_TEST" not in str(err.value)


def test_custom_tasks(tmp_path: Path) -> None:
    (tmp_path / "a.yaml").write_text(
        "instance_id: a\nimage_ref: img\nbase_commit: c\n"
        "problem_statement: p\ntest_command: [pytest]\n"
    )
    assert load_custom(tmp_path)[0].source == "custom"
    (tmp_path / "b.yaml").write_text(
        "instance_id: b\nbase_commit: c\nproblem_statement: p\ntest_command: [pytest]\n"
    )
    with pytest.raises(ConfigError):
        load_custom(tmp_path)
