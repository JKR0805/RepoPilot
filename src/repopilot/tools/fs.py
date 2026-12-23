"""list_files and read_range."""

from repopilot.errors import GuardError
from repopilot.tools.context import Outcome, ToolContext

MAX_ENTRIES = 400
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_LINES = 300
DEFAULT_LINES = 200


def read_bytes(ctx: ToolContext, path: str) -> bytes:
    """Read a resolved path, refusing missing and oversized files."""
    size = ctx.run(["stat", "-L", "-c", "%s %F", "--", path])
    if size.exit_code != 0:
        raise GuardError("not_found", ctx.relative(path))
    length, _, kind = size.out.strip().partition(" ")
    if not kind.startswith("regular"):
        raise GuardError("not_a_file", ctx.relative(path))
    if int(length) > MAX_FILE_BYTES:
        raise GuardError("too_large", ctx.relative(path))
    return ctx.sandbox.read_file(path)


def list_files(ctx: ToolContext, path: str, depth: int) -> Outcome:
    root = ctx.resolve(path)
    argv = ["find", root, "-mindepth", "1", "-maxdepth", str(depth)]
    argv += ["-not", "-path", "*/.git", "-not", "-path", "*/.git/*"]
    argv += ["-printf", "%y %p\\n"]
    result = ctx.run(argv)
    if result.exit_code != 0:
        raise GuardError("not_found", ctx.relative(root))
    entries = []
    for line in result.out.splitlines():
        kind, _, name = line.partition(" ")
        entries.append(ctx.relative(name) + ("/" if kind == "d" else ""))
    entries.sort()
    shown = entries[:MAX_ENTRIES]
    if len(entries) > MAX_ENTRIES:
        shown.append(f"[{len(entries) - MAX_ENTRIES} more entries not shown]")
    return Outcome("\n".join(shown) or "[empty]")


def read_range(ctx: ToolContext, path: str, start: int, end: int | None) -> Outcome:
    target = ctx.resolve(path)
    text = read_bytes(ctx, target).decode("utf-8", errors="replace")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    total = len(lines)
    if total == 0:
        return Outcome("[empty file]")
    if start > total:
        raise GuardError("out_of_range", f"file has {total} lines")
    last = start + DEFAULT_LINES - 1 if end is None else end
    if last < start:
        raise GuardError("out_of_range", "end is before start")
    last = min(last, start + MAX_LINES - 1, total)
    body = [f"{n}\t{lines[n - 1].removesuffix(chr(13))}" for n in range(start, last + 1)]
    body.append(f"[lines {start}-{last} of {total}]")
    return Outcome("\n".join(body))
