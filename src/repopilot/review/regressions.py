"""Which of the tests the model chose fail because of its change?

Tests that also fail on the original code are not the change's fault, and a test that fails only
once may be flaky, so a test is reported only if it fails with the change twice and passes without.
"""

import re
import time
from dataclasses import dataclass

from repopilot.errors import GuardError
from repopilot.tools import diff, selectors
from repopilot.tools.context import ToolContext

MAX_NAMES = 20
MAX_REPORTED = 10
WHOLE_RUN = "(the test command itself)"
# Python reuses compiled files when size and time in whole seconds match
_CLOCK_TICK_S = 1.1

_ANSI = re.compile(r"\x1b\[[0-9;]*m")
_FAILED = {
    "django": re.compile(r"^(?:ERROR|FAIL): (.+)$", re.M),
    "sympy": re.compile(r"^_+ (\S+\.py:\S+) _+$", re.M),
    "pytest": re.compile(r"^(?:FAILED|ERROR) (\S+\.py(?:::.+?)?)(?: - .*)?$", re.M),
    "other": re.compile(r"(?!)"),
}


@dataclass(frozen=True)
class Rerun:
    outcome: str
    names: list[str]
    broken: list[str]
    seconds: float


def failing(test_command: list[str], output: str) -> set[str]:
    """Names of the failing tests in the runner's output."""
    pattern = _FAILED[selectors.runner_of(test_command)]
    return {name.strip() for name in pattern.findall(_ANSI.sub("", output))}


def _run(ctx: ToolContext, names: list[str]) -> set[str] | None:
    """Failing tests, or None if the run says nothing (it timed out or ran no tests)."""
    command = ctx.task.test_command
    result = ctx.run([*command, *names], ctx.config.limits.test_timeout_s)
    output = result.out + result.err
    if result.timed_out or selectors.nothing_ran(command, output, result.exit_code):
        return None
    if result.exit_code == 0:
        return set()
    return failing(command, output) or {WHOLE_RUN}


def newly_failing(ctx: ToolContext, chosen: list[str], patch: str) -> Rerun:
    """Tests among `chosen` that pass on the original code and fail with `patch` applied."""
    started = time.monotonic()

    def report(outcome: str, broken: set[str] | None = None) -> Rerun:
        seconds = round(time.monotonic() - started, 1)
        return Rerun(outcome, names, sorted(broken or ()), seconds)

    names: list[str] = []
    if not chosen or not patch:
        return report("no_tests_recorded" if patch else "no_change")
    try:
        names = selectors.prepare(ctx, chosen[-MAX_NAMES:])
    except GuardError:
        return report("names_refused")
    after = _run(ctx, names)
    if after is None:
        return report("no_answer_with_change")
    if not after:
        return report("all_pass")
    sandbox, workdir = ctx.sandbox, ctx.task.workdir
    time.sleep(_CLOCK_TICK_S)
    try:
        diff.restore_workspace(sandbox, workdir, ctx.base_tree, "")
        before = _run(ctx, names)
    finally:
        time.sleep(_CLOCK_TICK_S)
        diff.restore_workspace(sandbox, workdir, ctx.base_tree, patch)
    if before is None or WHOLE_RUN in before:
        return report("no_answer_without_change")
    new = after - before
    if not new:
        return report("same_failures_without_change")
    new &= _run(ctx, names) or set()
    return report("broken" if new else "not_repeated", new)
