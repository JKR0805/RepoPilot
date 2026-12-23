from pathlib import Path

from repopilot.review import checks
from repopilot.sandbox.local_sandbox import LocalSandbox
from repopilot.schema import Task


def patch_for(path: str, lines: int = 1, new: bool = False) -> str:
    head = f"diff --git a/{path} b/{path}\n" + ("new file mode 100644\n" if new else "")
    body = "".join(f"+x{i}\n" for i in range(lines))
    return f"{head}--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n{body}"


def test_each_flag(repo: Path, sandbox: LocalSandbox, task: Task) -> None:
    def flags(patch: str, read: set[str]) -> list[str]:
        return checks.run(patch, read, sandbox, task)

    assert flags("", set()) == ["empty_patch"]
    assert flags(patch_for("tests/test_ops.py"), {"tests/test_ops.py"}) == ["test_files_modified"]
    assert flags(patch_for("calc/ops.py"), set()) == ["unread_file_modified"]
    assert flags(patch_for("notes.txt", new=True), set()) == []
    assert flags(patch_for("notes.txt", lines=201, new=True), set()) == ["large_patch"]
    many = "".join(patch_for(f"f{i}.txt", new=True) for i in range(6))
    assert flags(many, set()) == ["large_patch"]
    (repo / "calc" / "ops.py").write_text("def add(:\n")
    assert flags(patch_for("calc/ops.py"), {"calc/ops.py"}) == ["syntax_error"]


def test_parse_counts_only_hunk_lines() -> None:
    (change,) = checks.parse_patch(patch_for("a b.py", lines=3))
    assert (change.path, change.added, change.removed, change.is_new) == ("a b.py", 3, 0, False)
