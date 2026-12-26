from pathlib import Path

from helpers import OPS, TEST_OPS, Tools


def test_script_sees_the_repository_and_its_edits(tools: Tools) -> None:
    code = "from calc.ops import add\nprint(add(2, 3))"
    assert tools("run_python", code=code).output == "exit status 0\n-1\n"
    tools("apply_edit", path="calc/ops.py", old="a - b", new="a + b")
    assert tools("run_python", code=code).output == "exit status 0\n5\n"


def test_script_changes_are_undone_and_edits_kept(tools: Tools, repo: Path) -> None:
    tools("apply_edit", path="calc/ops.py", old="a - b", new="a + b")
    code = (
        "import os\n"
        "open('calc/ops.py', 'a').write('X = 1')\n"
        "os.remove('tests/test_ops.py')\n"
        "open('new.py', 'w').write('x')\n"
    )
    result = tools("run_python", code=code)
    assert result.ok and "were undone" in result.output
    assert (repo / "calc" / "ops.py").read_text() == OPS.replace("a - b", "a + b")
    assert (repo / "tests" / "test_ops.py").read_text() == TEST_OPS
    assert not (repo / "new.py").exists()
    assert "X = 1" not in tools("show_diff").output


def test_failing_script_is_a_result(tools: Tools) -> None:
    result = tools("run_python", code="open('calc/ops.py', 'w'); raise ValueError('boom')")
    assert result.ok and result.exit_status == 1
    assert "boom" in result.output and "were undone" in result.output


def test_long_output_keeps_the_status(tools: Tools) -> None:
    result = tools("run_python", code="print('x' * 100000)")
    assert result.output.startswith("exit status 0") and len(result.output) <= 8000


def test_blocked_test_file_points_to_run_python(tools: Tools) -> None:
    result = tools("apply_edit", path="test_repro.py", old="", new="x = 1\n")
    assert result.rejected_reason == "test_file_edit_blocked" and "run_python" in result.output
