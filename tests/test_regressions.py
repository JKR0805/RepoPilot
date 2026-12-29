from pathlib import Path

import pytest
from helpers import make_config, make_repo, make_task

from repopilot.review import regressions
from repopilot.review.regressions import failing, newly_failing
from repopilot.sandbox.local_sandbox import LocalSandbox
from repopilot.tools.context import ToolContext
from repopilot.tools.diff import snapshot_tree, workspace_patch

SPLIT = """from calc.ops import add


def test_add():
    assert add(2, 3) == 5


def test_zero():
    assert add(2, 0) == 2


def test_minus():
    assert add(5, 3) == 2
"""


@pytest.mark.parametrize(
    ("command", "output", "expected"),
    [
        (
            ["./tests/runtests.py"],
            "ERROR: test_a (app.tests.T)\nText\nFAIL: test_b (app.tests.T) (i=1)\n",
            {"test_a (app.tests.T)", "test_b (app.tests.T) (i=1)"},
        ),
        (
            ["bin/test", "-C"],
            "____ sympy/polys/tests/test_x.py:test_f ____\n________________\n",
            {"sympy/polys/tests/test_x.py:test_f"},
        ),
        (
            ["pytest", "-rA"],
            "\x1b[31mFAILED\x1b[0m tests/test_a.py::\x1b[1mtest_x[a b]\x1b[0m - assert 1 - 2\n"
            "ERROR tests/test_b.py - ImportError\nPASSED tests/test_a.py::test_y\n"
            "ERROR: not found: tests/test_c.py::test_z\n",
            {"tests/test_a.py::test_x[a b]", "tests/test_b.py"},
        ),
    ],
)
def test_failing_names_are_read_per_runner(
    command: list[str], output: str, expected: set[str]
) -> None:
    assert failing(command, output) == expected


def changed(tmp_path: Path, new: str) -> tuple[ToolContext, Path, str]:
    repo = make_repo(tmp_path / "repo")
    (repo / "tests" / "test_ops.py").write_text(SPLIT)
    sandbox, task = LocalSandbox(repo), make_task(repo)
    base = snapshot_tree(sandbox, task.workdir)
    ops = repo / "calc" / "ops.py"
    ops.write_text(ops.read_text().replace("a - b", new))
    patch = workspace_patch(sandbox, task.workdir, base, ["calc/ops.py"])
    return ToolContext(sandbox, task, make_config(), base), ops, patch


def test_only_tests_the_change_broke_are_reported(tmp_path: Path) -> None:
    # test_add fails before and after, test_minus only after; same length, so the
    # compiled file of one version must not be used for the other
    ctx, ops, patch = changed(tmp_path, "a * 1")
    found = newly_failing(ctx, ["tests/test_ops.py"], patch)
    assert (found.outcome, found.broken) == ("broken", ["tests/test_ops.py::test_minus"])
    assert "a * 1" in ops.read_text()
    assert workspace_patch(ctx.sandbox, ctx.task.workdir, ctx.base_tree, ["calc/ops.py"]) == patch


def test_nothing_is_reported_without_new_failures(tmp_path: Path) -> None:
    ctx, _, patch = changed(tmp_path, "a -  b")
    cases = {
        "tests/test_ops.py": "same_failures_without_change",
        "tests/absent.py": "no_answer_with_change",
        "-k x": "names_refused",
    }
    for name, outcome in cases.items():
        found = newly_failing(ctx, [name], patch)
        assert (found.outcome, found.broken) == (outcome, [])
    assert newly_failing(ctx, [], patch).outcome == "no_tests_recorded"


def test_a_test_that_fails_only_once_is_not_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _, patch = changed(tmp_path, "a + b")
    runs = iter([{"t1", "t2"}, set(), {"t2"}])
    monkeypatch.setattr(regressions, "_run", lambda ctx, names: next(runs))
    assert newly_failing(ctx, ["tests/test_ops.py"], patch).broken == ["t2"]
