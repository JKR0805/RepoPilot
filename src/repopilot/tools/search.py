"""search_text and find_symbol, both grep-based."""

from repopilot.errors import GuardError
from repopilot.tools.context import Outcome, ToolContext

MAX_MATCHES = 100
MAX_LINE_CHARS = 300
NO_MATCHES = "[no matches]"
LITERAL_HINT = (
    " the pattern was matched as literal text; set fixed to false for a regular expression"
)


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


def search_text(ctx: ToolContext, pattern: str, path: str, fixed: bool) -> Outcome:
    root = ctx.resolve(path)
    mode = "-F" if fixed else "-E"
    outcome = _grep(ctx, ["grep", "-rnIH", "--exclude-dir=.git", mode, "-e", pattern, "--", root])
    if fixed and outcome.output == NO_MATCHES:
        return Outcome(NO_MATCHES + LITERAL_HINT)
    return outcome


def find_symbol(ctx: ToolContext, name: str) -> Outcome:
    definition = rf"^[[:space:]]*(async[[:space:]]+)?(def|class)[[:space:]]+{name}\b"
    assignment = rf"^{name}[[:space:]]*="
    argv = ["grep", "-rnIH", "--exclude-dir=.git", "--include=*.py", "-E"]
    argv += ["-e", definition, "-e", assignment, "--", ctx.task.workdir]
    return _grep(ctx, argv)
