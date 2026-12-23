from pathlib import Path

from helpers import Tools

from repopilot.sandbox.local_sandbox import LocalSandbox
from repopilot.schema import Task


def test_unique_replacement(tools: Tools, repo: Path) -> None:
    result = tools("apply_edit", path="calc/ops.py", old="a - b", new="a + b")
    assert result.output == "edited calc/ops.py: -1 +1 lines"
    assert "a + b" in (repo / "calc" / "ops.py").read_text()
    assert "+    return a + b" in tools("show_diff").output


def test_zero_and_two_matches(tools: Tools) -> None:
    assert (
        tools("apply_edit", path="calc/ops.py", old="zzz", new="y").rejected_reason == "not_found"
    )
    result = tools("apply_edit", path="calc/ops.py", old="a", new="y")
    assert result.rejected_reason == "ambiguous" and "times" in result.output


def test_strict_blocks_test_files(tools: Tools, repo: Path) -> None:
    result = tools("apply_edit", path="tests/test_ops.py", old="== 5", new="== -1")
    assert result.rejected_reason == "test_file_edit_blocked"
    assert "== 5" in (repo / "tests" / "test_ops.py").read_text()


def test_non_strict_allows_test_files(sandbox: LocalSandbox, task: Task) -> None:
    tools = Tools(sandbox, task, strict_tests=False)
    assert tools("apply_edit", path="tests/test_ops.py", old="== 5", new="== -1").ok


def test_create_and_refuse_overwrite(tools: Tools, repo: Path) -> None:
    assert tools("apply_edit", path="calc/new/mod.py", old="", new="X = 1\n").ok
    assert (repo / "calc" / "new" / "mod.py").read_text() == "X = 1\n"
    again = tools("apply_edit", path="calc/new/mod.py", old="", new="X = 2\n")
    assert again.rejected_reason == "file_exists"
    ignored = tools("apply_edit", path="__pycache__/x.py", old="", new="X")
    assert ignored.rejected_reason == "ignored_path"


def test_crlf_and_latin1_survive(tools: Tools, repo: Path) -> None:
    (repo / "w.txt").write_bytes(b"caf\xe9\r\none\r\ntwo\r\n")
    assert tools("apply_edit", path="w.txt", old="one\ntwo", new="1\n2").ok
    assert (repo / "w.txt").read_bytes() == b"caf\xe9\r\n1\r\n2\r\n"
