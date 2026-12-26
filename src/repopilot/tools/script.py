"""run_python: a short script in the task's container. It cannot leave changes in the repository.

The script can start processes, so what contains it is the container (no network, no mounts, no
capabilities), exactly as for the repository code that run_tests executes.
"""

from repopilot.errors import GuardError
from repopilot.tools.context import Outcome, ToolContext
from repopilot.tools.diff import discard_changes, snapshot_tree
from repopilot.tools.guards import truncate

DISCARDED = "[the script changed files in the repository; those changes were undone]\n"


def run_python(ctx: ToolContext, code: str) -> Outcome:
    if "\x00" in code:
        raise GuardError("invalid_text")
    sandbox, workdir = ctx.sandbox, ctx.task.workdir
    before = snapshot_tree(sandbox, workdir)
    result = ctx.run(["python", "-c", code])
    changed = discard_changes(sandbox, workdir, before)
    status = "timed out" if result.timed_out else f"exit status {result.exit_code}"
    header = f"{status}\n" + (DISCARDED if changed else "")
    body, _ = truncate(
        result.out + result.err, max(ctx.config.max_tool_output_chars - len(header) - 80, 0)
    )
    return Outcome(header + (body or "[no output]"), exit_status=result.exit_code)
