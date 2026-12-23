"""Deterministic checks on the final diff."""

import re
from dataclasses import dataclass

from repopilot.sandbox.base import Sandbox
from repopilot.schema import Task
from repopilot.tools.guards import is_test_path

LARGE_LINES = 200
LARGE_FILES = 5
_HEADER = re.compile(r'^diff --git "?a/(.*?)"? "?b/\1"?$')


@dataclass
class FileChange:
    path: str
    is_new: bool = False
    added: int = 0
    removed: int = 0


def parse_patch(patch: str) -> list[FileChange]:
    changes: list[FileChange] = []
    in_hunk = False
    for line in patch.split("\n"):
        if line.startswith("diff --git "):
            match = _HEADER.match(line)
            changes.append(FileChange(match.group(1) if match else line))
            in_hunk = False
        elif not changes:
            continue
        elif line.startswith("@@"):
            in_hunk = True
        elif not in_hunk:
            changes[-1].is_new |= line.startswith("new file mode")
        elif line.startswith("+"):
            changes[-1].added += 1
        elif line.startswith("-"):
            changes[-1].removed += 1
    return changes


def run(patch: str, files_read: set[str], sandbox: Sandbox, task: Task) -> list[str]:
    changes = parse_patch(patch)
    if not changes:
        return ["empty_patch"]
    flags = []
    if any(is_test_path(c.path) for c in changes):
        flags.append("test_files_modified")
    if any(not c.is_new and c.path not in files_read for c in changes):
        flags.append("unread_file_modified")
    if len(changes) > LARGE_FILES or sum(c.added + c.removed for c in changes) > LARGE_LINES:
        flags.append("large_patch")
    for change in changes:
        if change.path.endswith(".py"):
            argv = ["python", "-m", "py_compile", f"{task.workdir}/{change.path}"]
            if sandbox.exec(argv, task.workdir, 60).exit_code != 0:
                flags.append("syntax_error")
                break
    return flags
