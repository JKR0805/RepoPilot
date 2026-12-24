from pathlib import Path

import pytest

from repopilot.errors import GuardError
from repopilot.sandbox.local_sandbox import LocalSandbox
from repopilot.tools.guards import check_selector, is_test_path, resolve_path, truncate


@pytest.mark.parametrize(
    ("path", "code"),
    [
        ("../etc/passwd", "outside_workspace"),
        ("/etc/passwd", "outside_workspace"),
        ("a/../../x", "outside_workspace"),
        (".git/config", "git_internal"),
        ("", "invalid_path"),
        ("a\x00b", "invalid_path"),
        ("x" * 401, "invalid_path"),
    ],
)
def test_rejected_paths(repo: Path, sandbox: LocalSandbox, path: str, code: str) -> None:
    with pytest.raises(GuardError) as err:
        resolve_path(str(repo), path, sandbox)
    assert err.value.code == code


def test_symlink_escape(repo: Path, sandbox: LocalSandbox, tmp_path: Path) -> None:
    (repo / "out").symlink_to(tmp_path)
    with pytest.raises(GuardError) as err:
        resolve_path(str(repo), "out/secret", sandbox)
    assert err.value.code == "symlink_escape"


def test_symlink_into_git(repo: Path, sandbox: LocalSandbox) -> None:
    (repo / "g").symlink_to(repo / ".git")
    with pytest.raises(GuardError) as err:
        resolve_path(str(repo), "g/config", sandbox)
    assert err.value.code == "git_internal"


def test_valid_path(repo: Path, sandbox: LocalSandbox) -> None:
    assert resolve_path(str(repo), "calc/ops.py", sandbox) == f"{repo}/calc/ops.py"


@pytest.mark.parametrize("selector", ["-k foo", "a;rm -rf /", "../x", "$(id)", "a\nb", ""])
def test_bad_selectors(selector: str) -> None:
    with pytest.raises(GuardError):
        check_selector(selector)


def test_good_selector() -> None:
    check_selector("tests/test_ops.py::test_add")


def test_is_test_path() -> None:
    assert all(map(is_test_path, ["tests/a.py", "a/testing/b", "test_x.py", "x_test.py"]))
    assert is_test_path("pkg/conftest.py")
    assert not any(map(is_test_path, ["calc/ops.py", "latest/x.py", "contest.py"]))


def test_truncate() -> None:
    text, cut = truncate("H" * 100 + "T" * 100, 30)
    assert cut
    assert text.startswith("H" * 20)
    assert text.endswith("T" * 10)
    assert "truncated 170 chars" in text


def test_outside_refusal_says_where_to_look(repo: Path, sandbox: LocalSandbox) -> None:
    with pytest.raises(GuardError) as err:
        resolve_path(str(repo), "/elsewhere", sandbox)
    assert str(repo) in err.value.detail
