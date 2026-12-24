"""Validation applied to every tool argument before it reaches the sandbox."""

import posixpath
import re

from repopilot.errors import GuardError
from repopilot.sandbox.base import Sandbox

MAX_PATH_CHARS = 400
_SELECTOR = re.compile(r"[A-Za-z0-9_./:\-\[\]=, ]{1,300}")
_TEST_DIRS = {"test", "tests", "testing"}


def _inside(path: str, workdir: str) -> bool:
    return path == workdir or path.startswith(workdir.rstrip("/") + "/")


def resolve_path(workdir: str, user_path: str, sandbox: Sandbox) -> str:
    if not user_path or "\x00" in user_path or len(user_path) > MAX_PATH_CHARS:
        raise GuardError("invalid_path")
    joined = user_path if posixpath.isabs(user_path) else posixpath.join(workdir, user_path)
    path = posixpath.normpath(joined)
    if not _inside(path, workdir):
        hint = f"use a path inside {workdir}; relative paths start there"
        raise GuardError("outside_workspace", hint)
    if ".git" in path[len(workdir) :].split("/"):
        raise GuardError("git_internal")

    real_path = _realpath(path, workdir, sandbox)
    real_root = _realpath(workdir, workdir, sandbox)
    if not _inside(real_path, real_root):
        raise GuardError("symlink_escape")
    if ".git" in real_path[len(real_root) :].split("/"):
        raise GuardError("git_internal")
    return path


def _realpath(path: str, workdir: str, sandbox: Sandbox) -> str:
    result = sandbox.exec(["realpath", "-m", "--", path], workdir, 30)
    if result.exit_code != 0:
        raise GuardError("invalid_path")
    return result.stdout.decode("utf-8", errors="surrogateescape").removesuffix("\n")


def is_test_path(rel_path: str) -> bool:
    parts = [p for p in rel_path.split("/") if p not in ("", ".")]
    if not parts:
        return False
    name = parts[-1]
    if any(p in _TEST_DIRS for p in parts):
        return True
    if name == "conftest.py":
        return True
    return name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))


def check_selector(sel: str) -> None:
    if not _SELECTOR.fullmatch(sel) or sel.startswith("-") or ".." in sel:
        raise GuardError("invalid_selector", sel[:80])


def truncate(text: str, limit: int) -> tuple[str, bool]:
    if len(text) <= limit:
        return text, False
    head = limit * 2 // 3
    tail = limit // 3
    removed = len(text) - head - tail
    middle = f"\n...[truncated {removed} chars]...\n"
    return text[:head] + middle + (text[-tail:] if tail else ""), True
