"""apply_edit: exact string replacement, on bytes."""

from repopilot.errors import GuardError
from repopilot.tools.context import Outcome, ToolContext
from repopilot.tools.fs import MAX_FILE_BYTES, read_bytes
from repopilot.tools.guards import is_test_path

TRY_INSTEAD = "to try something out, pass a script to run_python instead of creating a file"


def apply_edit(ctx: ToolContext, path: str, old: str, new: str) -> Outcome:
    target = ctx.resolve(path)
    rel = ctx.relative(target)
    if ctx.config.strict_tests and is_test_path(rel):
        raise GuardError("test_file_edit_blocked", f"{rel}; {TRY_INSTEAD}")
    # writing through a symlink would change a file that the patch does not list
    real = ctx.run(["realpath", "-m", "--", target, ctx.task.workdir]).out.splitlines()
    if len(real) != 2 or real[0] != f"{real[1]}/{rel}":
        raise GuardError("symlink_path", rel)
    try:
        old_bytes, new_bytes = old.encode("utf-8"), new.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise GuardError("invalid_text") from exc

    exists = ctx.run(["test", "-e", target]).exit_code == 0
    if not old_bytes:
        if exists:
            raise GuardError("file_exists", rel)
        # an ignored file would silently drop out of the patch
        if ctx.run(["git", "check-ignore", "-q", "--", rel]).exit_code == 0:
            raise GuardError("ignored_path", rel)
        data = new_bytes
        removed = 0
    else:
        current = read_bytes(ctx, target)
        count = current.count(old_bytes)
        if count == 0 and b"\r\n" in current:
            old_bytes = old_bytes.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            new_bytes = new_bytes.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            count = current.count(old_bytes)
        if count == 0:
            raise GuardError("not_found", f"`old` does not occur in {rel}")
        if count > 1:
            raise GuardError("ambiguous", f"`old` occurs {count} times in {rel}")
        data = current.replace(old_bytes, new_bytes, 1)
        removed = _lines(old_bytes)
    if len(data) > MAX_FILE_BYTES:
        raise GuardError("too_large", rel)
    ctx.sandbox.write_file(target, data)
    return Outcome(f"edited {rel}: -{removed} +{_lines(new_bytes)} lines")


def _lines(data: bytes) -> int:
    return data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)
