from pathlib import Path

from helpers import Tools


def test_list_files_excludes_git(tools: Tools) -> None:
    out = tools("list_files").output.splitlines()
    assert "calc/ops.py" in out and "tests/" in out
    assert not any(line == ".git/" or line.startswith(".git/") for line in out)
    assert out == sorted(out)


def test_read_range_numbers_and_total(tools: Tools) -> None:
    out = tools("read_range", path="calc/ops.py").output
    assert out == "1\tdef add(a, b):\n2\t    return a - b\n[lines 1-2 of 2]"


def test_read_range_clipped(tools: Tools, repo: Path) -> None:
    (repo / "big.py").write_text("x\n" * 1000)
    out = tools("read_range", path="big.py", start=1, end=900).output
    assert out.endswith("[lines 1-300 of 1000]")


def test_read_range_limits(tools: Tools, repo: Path) -> None:
    (repo / "huge").write_bytes(b"a" * (2 * 1024 * 1024 + 1))
    assert tools("read_range", path="huge").rejected_reason == "too_large"
    assert tools("read_range", path="calc").rejected_reason == "not_a_file"
    assert tools("read_range", path="nope.py").rejected_reason == "not_found"
