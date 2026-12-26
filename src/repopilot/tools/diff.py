"""Workspace snapshot, patch capture, restore, and show_diff.

The patch is taken against a snapshot of the workspace as the sandbox started, and
only over files the agent edited, so image setup changes and test by-products never
enter it (see docs/decisions.md).
"""

from repopilot.errors import SandboxError
from repopilot.sandbox.base import ExecResult, Sandbox
from repopilot.tools.context import Outcome, ToolContext

_GIT = [
    "git",
    "-c",
    "core.fileMode=false",
    "-c",
    "core.hooksPath=/dev/null",
    "-c",
    "core.quotepath=false",
    "-c",
    "core.autocrlf=false",
]
_DIFF = ["diff", "--cached", "--binary", "--no-renames", "--no-ext-diff", "--no-textconv"]
_TIMEOUT = 120


def git(sandbox: Sandbox, workdir: str, *args: str) -> ExecResult:
    result = sandbox.exec([*_GIT, *args], workdir, _TIMEOUT)
    if result.exit_code != 0 or result.timed_out:
        raise SandboxError(f"git {args[0]} failed: {result.err.strip()[:300]}")
    return result


def snapshot_tree(sandbox: Sandbox, workdir: str) -> str:
    """Record the current workspace as a git tree and return its hash."""
    git(sandbox, workdir, "add", "-A")
    return git(sandbox, workdir, "write-tree").out.strip()


def workspace_patch(sandbox: Sandbox, workdir: str, base_tree: str, paths: list[str]) -> str:
    """The patch of `paths` against `base_tree`, byte-exact."""
    if not paths:
        return ""
    spec = [f":(literal){p}" for p in paths]
    git(sandbox, workdir, "add", "-A", "--", *spec)
    raw = git(sandbox, workdir, *_DIFF, base_tree, "--", *spec).stdout
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        # Non-UTF-8 content cannot travel as JSON text; a binary patch is pure ASCII.
        attrs = f"{workdir}/.git/repopilot_attributes"
        sandbox.write_file(attrs, b"* -diff\n")
        raw = git(
            sandbox, workdir, "-c", f"core.attributesFile={attrs}", *_DIFF, base_tree, "--", *spec
        ).stdout
        return raw.decode("utf-8", errors="strict")


def discard_changes(sandbox: Sandbox, workdir: str, tree: str) -> bool:
    """Reset the workspace to `tree`. True if anything had changed. Ignored files are left."""
    if snapshot_tree(sandbox, workdir) == tree:
        return False
    git(sandbox, workdir, "read-tree", "--reset", "-u", tree)
    return True


def restore_workspace(sandbox: Sandbox, workdir: str, base_tree: str, patch: str) -> None:
    """Reset the workspace to the snapshot, then re-apply `patch`. Safe to repeat."""
    discard_changes(sandbox, workdir, base_tree)
    if patch:
        path = f"{workdir}/.git/repopilot.patch"
        sandbox.write_file(path, patch.encode("utf-8"))
        git(sandbox, workdir, "apply", "--index", "--binary", "--whitespace=nowarn", path)


def show_diff(ctx: ToolContext, edited: list[str]) -> Outcome:
    patch = workspace_patch(ctx.sandbox, ctx.task.workdir, ctx.base_tree, edited)
    return Outcome(patch or "[no changes]")
