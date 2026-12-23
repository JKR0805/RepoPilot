"""run_tests: the task's test command plus validated selectors, nothing else."""

import shlex

from repopilot.tools.context import Outcome, ToolContext
from repopilot.tools.guards import check_selector, truncate


def run_tests(ctx: ToolContext, selectors: list[str]) -> Outcome:
    for selector in selectors:
        check_selector(selector)
    argv = [*ctx.task.test_command, *selectors]
    result = ctx.run(argv, ctx.config.limits.test_timeout_s)
    status = "timed out" if result.timed_out else f"exit status {result.exit_code}"
    header = f"{status}\ncommand: {shlex.join(argv)}\n"
    # leave room for the header so the registry's truncation never cuts the status
    body, _ = truncate(result.out + result.err, ctx.config.max_tool_output_chars - len(header) - 80)
    return Outcome(header + body, exit_status=result.exit_code)
