"""search_text and find_symbol, both grep-based."""

import re

from repopilot.errors import GuardError
from repopilot.tools.context import Outcome, ToolContext

MAX_MATCHES = 100
MAX_LINE_CHARS = 300
NO_MATCHES = "[no matches]"
AS_REGEX = "[no literal match; these lines match the pattern as a regular expression]\n"
_REGEX_CHARS = re.compile(r"[.\\|*+?\[\](){}^$]")


def _grep(ctx: ToolContext, argv: list[str]) -> Outcome:
    result = ctx.run(argv)
    if result.timed_out:
        raise GuardError("timeout")
    # grep: 0 = matches, 1 = none, 2 = error (but it may still have printed matches)
    if result.exit_code > 1 and not result.out:
        raise GuardError("search_failed", result.err.strip()[:200])
    prefix = ctx.task.workdir.rstrip("/") + "/"
    lines = sorted((line.removeprefix(prefix) for line in result.out.splitlines()), key=_sort_key)
    shown = [line[:MAX_LINE_CHARS] for line in lines[:MAX_MATCHES]]
    if len(lines) > MAX_MATCHES:
        shown.append(f"[{len(lines) - MAX_MATCHES} more matches not shown]")
    return Outcome("\n".join(shown) or NO_MATCHES)


def _sort_key(line: str) -> tuple[str, int]:
    name, _, rest = line.partition(":")
    number = rest.partition(":")[0]
    return name, int(number) if number.isdigit() else 0


def search_text(
    ctx: ToolContext, pattern: str, path: str, fixed: bool, include: str | None
) -> Outcome:
    root = ctx.resolve(path)
    argv = ["grep", "-rnIH", "--exclude-dir=.git"]
    if include:
        argv.append(f"--include={include}")
    tail = ["-e", pattern, "--", root]
    outcome = _grep(ctx, [*argv, "-F" if fixed else "-E", *tail])
    if not fixed or outcome.output != NO_MATCHES or not _REGEX_CHARS.search(pattern):
        return outcome
    try:
        retry = _grep(ctx, [*argv, "-E", *tail])
    except GuardError:  # not a valid regular expression either
        return outcome
    return outcome if retry.output == NO_MATCHES else Outcome(AS_REGEX + retry.output)


def find_symbol(ctx: ToolContext, name: str) -> Outcome:
    definition = rf"^[[:space:]]*(async[[:space:]]+)?(def|class)[[:space:]]+{name}\b"
    assignment = rf"^{name}[[:space:]]*="
    argv = ["grep", "-rnIH", "--exclude-dir=.git", "--include=*.py", "-E"]
    argv += ["-e", definition, "-e", assignment, "--", ctx.task.workdir]
    return _grep(ctx, argv)
