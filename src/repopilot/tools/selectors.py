"""Test names: what each runner accepts, and whether any test ran."""

import posixpath
import re
from typing import Literal

from repopilot.errors import GuardError
from repopilot.tools.context import ToolContext
from repopilot.tools.guards import check_selector

Runner = Literal["django", "sympy", "pytest", "other"]

_HINTS: dict[Runner, str] = {
    "django": (
        "name tests as app.module.Class.method, starting from a directory inside tests/, "
        "for example `queries.tests` or `auth_tests.test_views.LoginTest`"
    ),
    "sympy": (
        "name tests by file, for example `sympy/core/tests/test_basic.py`, "
        "or one test as `sympy/core/tests/test_basic.py::test_equality`"
    ),
    "pytest": (
        "name tests by file path from the repository root, for example `path/to/test_x.py`, "
        "`path/to/test_x.py::test_name` or `path/to/test_x.py::TestClass::test_name`"
    ),
    "other": "name the tests the way the test command expects",
}
_NO_OPTIONS = "command-line options such as -k are not accepted"


def runner_of(test_command: list[str]) -> Runner:
    names = {posixpath.basename(part) for part in test_command}
    if "runtests.py" in names:
        return "django"
    if "bin/test" in test_command:
        return "sympy"
    return "pytest" if names & {"pytest", "py.test", "tox"} else "other"


def hint_for(test_command: list[str]) -> str:
    return f"{_HINTS[runner_of(test_command)]}; {_NO_OPTIONS}"


def prepare(ctx: ToolContext, selectors: list[str]) -> list[str]:
    """Turn the model's selectors into arguments its runner understands."""
    command = ctx.task.test_command
    hint = hint_for(command)
    root = ctx.task.workdir.rstrip("/") + "/"
    names: list[str] = []
    for selector in selectors:
        try:
            check_selector(selector)
        except GuardError as exc:
            raise GuardError(exc.code, f"{exc.detail}: {hint}") from exc
        # a parametrised id may hold spaces; elsewhere a space separates names or options
        parts = [selector] if "[" in selector else selector.split()
        if any(p.startswith("-") for p in selector.partition("[")[0].split()):
            raise GuardError("invalid_selector", f"{selector[:80]}: {hint}")
        names += [p.removeprefix(root).removeprefix("./") for p in parts]
    if not names or any(n.rstrip("/") in ("", ".", ctx.task.workdir) for n in names):
        raise GuardError("selectors_required", f"the whole suite is too slow; {hint}")

    runner = runner_of(command)
    if runner == "django":
        labels = [_django_label(n) for n in names]
        if not all(labels):
            raise GuardError("selectors_required", f"the whole suite is too slow; {hint}")
        return labels
    if runner == "other":
        return names
    names = [_path_from_dotted(ctx, n) for n in names]
    return _sympy_args(names) if runner == "sympy" else names


def _django_label(name: str) -> str:
    path, *inner = name.split("::")
    label = path.rstrip("/").removesuffix(".py").replace("/", ".")
    label = "" if label == "tests" else label.removeprefix("tests.")
    return ".".join([label, *inner]) if label else ""


def _path_from_dotted(ctx: ToolContext, name: str) -> str:
    """`pkg.tests.test_x.test_name` -> `pkg/tests/test_x.py::test_name`, if that file exists."""
    dotted, *inner = name.split("::")
    if "/" in dotted or "[" in dotted or "." not in dotted or dotted.endswith(".py"):
        return name
    parts = dotted.split(".")
    files = ["/".join(parts[:n]) + ".py" for n in range(len(parts), 0, -1)]
    found = ctx.run(["ls", "-d", "--", *files]).out.splitlines()
    for depth, file in zip(range(len(parts), 0, -1), files, strict=True):
        if file in found:
            return "::".join([file, *parts[depth:], *inner])
    return name


def _sympy_args(names: list[str]) -> list[str]:
    """bin/test takes files, and silently runs nothing for `file::test`. One name becomes -k."""
    split = [n.split("::") for n in names]
    files = list(dict.fromkeys(s[0] for s in split))
    wanted = {s[-1] if len(s) > 1 else "" for s in split}
    only = wanted.pop() if len(wanted) == 1 else ""
    # -k takes every argument after it, so it goes last
    return [*files, "-k", only] if only else files


def nothing_ran(test_command: list[str], output: str, exit_code: int) -> bool:
    """True if the runner did not run a single test, whatever its exit status says."""
    runner = runner_of(test_command)
    if runner == "pytest":
        return exit_code in (4, 5)
    if runner == "django":
        # an unknown label becomes a placeholder test that fails on import
        ran = re.search(r"^Ran (\d+) tests?", output, re.M)
        loaded = int(ran.group(1)) if ran else 0
        return loaded <= len(re.findall(r"^ERROR: .*_FailedTest", output, re.M))
    if runner == "sympy":
        done = re.search(r"tests finished: (.*), in ", output)
        return done is not None and not any(int(n) for n in re.findall(r"\d+", done.group(1)))
    return False
