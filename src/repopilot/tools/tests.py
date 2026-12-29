"""run_tests: the task's test command plus validated selectors, nothing else."""

import shlex

from repopilot.tools import selectors as names
from repopilot.tools.context import Outcome, ToolContext
from repopilot.tools.guards import truncate

NOTHING_RAN = "NO TESTS RAN"


def run_tests(ctx: ToolContext, selectors: list[str]) -> Outcome:
    command = ctx.task.test_command
    argv = [*command, *names.prepare(ctx, selectors)]
    result = ctx.run(argv, ctx.config.limits.test_timeout_s)
    status = "timed out" if result.timed_out else f"exit status {result.exit_code}"
    header = f"{status}\ncommand: {shlex.join(argv)}\n"
    output = result.out + result.err
    if not result.timed_out and names.nothing_ran(command, output, result.exit_code):
        header = f"{NOTHING_RAN}, so this is not a pass: {names.hint_for(command)}\n{header}"
    # leave room for the header so the registry's truncation never cuts the status
    body, _ = truncate(output, max(ctx.config.max_tool_output_chars - len(header) - 80, 0))
    return Outcome(header + body, exit_status=result.exit_code)
