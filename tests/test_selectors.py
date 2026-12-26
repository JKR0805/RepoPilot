import pytest
from helpers import Tools

from repopilot.errors import GuardError
from repopilot.tools.context import ToolContext
from repopilot.tools.selectors import hint_for, nothing_ran, prepare

DJANGO = ["./tests/runtests.py", "--verbosity", "2"]
SYMPY = ["env", "PYTHONWARNINGS=ignore", "bin/test", "-C", "--verbose"]
TOX = ["tox", "--current-env", "-epy39", "-v", "--"]
PYTEST = ["pytest", "-rA"]


def ready(tools: Tools, command: list[str], *names: str) -> list[str]:
    task = tools.registry.task.model_copy(update={"test_command": command})
    context = ToolContext(tools.spy, task, tools.registry.config, tools.base)
    return prepare(context, list(names))


@pytest.mark.parametrize(
    ("name", "label"),
    [
        ("tests/ordering/tests.py", "ordering.tests"),
        ("tests/ordering/", "ordering"),
        ("ordering", "ordering"),
        ("tests.httpwrappers.tests", "httpwrappers.tests"),
        (
            "tests/auth_tests/test_views.py::LoginTest::test_it",
            "auth_tests.test_views.LoginTest.test_it",
        ),
        ("queries.tests.QueryTest.test_a", "queries.tests.QueryTest.test_a"),
    ],
)
def test_django_labels(tools: Tools, name: str, label: str) -> None:
    assert ready(tools, DJANGO, name) == [label]


def test_dotted_name_becomes_a_path_only_if_the_file_exists(tools: Tools) -> None:
    for command in (PYTEST, TOX):
        assert ready(tools, command, "tests.test_ops.test_add") == ["tests/test_ops.py::test_add"]
        assert ready(tools, command, "tests.test_ops") == ["tests/test_ops.py"]
        assert ready(tools, command, "tests.absent.test_add") == ["tests.absent.test_add"]


def test_pytest_names_are_kept(tools: Tools) -> None:
    root = tools.registry.task.workdir
    names = ["tests/a.py::T::test_x[1.5, a b]", f"{root}/tests/a.py"]
    assert ready(tools, PYTEST, *names) == [names[0], "tests/a.py"]
    assert ready(tools, PYTEST, "tests/a.py tests/b.py") == ["tests/a.py", "tests/b.py"]


def test_sympy_takes_files_and_one_keyword(tools: Tools) -> None:
    assert ready(tools, SYMPY, "s/t.py::test_a") == ["s/t.py", "-k", "test_a"]
    assert ready(tools, SYMPY, "s/t.py::T::test_a") == ["s/t.py", "-k", "test_a"]
    # two different names cannot share one -k, so the whole files run
    assert ready(tools, SYMPY, "s/t.py::test_a", "s/t.py::test_b") == ["s/t.py"]
    assert ready(tools, SYMPY, "s/t.py::test_a", "s/u.py") == ["s/t.py", "s/u.py"]


@pytest.mark.parametrize("command", [DJANGO, SYMPY, TOX, PYTEST])
@pytest.mark.parametrize("name", ["", ".", "./", "/testbed-root"])
def test_whole_suite_is_refused(tools: Tools, command: list[str], name: str) -> None:
    names = [] if not name else [tools.registry.task.workdir if "root" in name else name]
    with pytest.raises(GuardError) as error:
        ready(tools, command, *names)
    assert error.value.code == "selectors_required" and hint_for(command) in error.value.detail


def test_django_tests_directory_is_the_whole_suite(tools: Tools) -> None:
    for name in ("tests", "tests/"):
        with pytest.raises(GuardError):
            ready(tools, DJANGO, name)


@pytest.mark.parametrize("name", ["a.py -k foo", "a.py -x --capture=no", "a.py -k x[1]", "-k a"])
def test_options_are_refused_with_the_format(tools: Tools, name: str) -> None:
    with pytest.raises(GuardError) as error:
        ready(tools, PYTEST, name)
    assert error.value.code == "invalid_selector" and "file path" in error.value.detail


FAILED_IMPORT = "ERROR: test_x (unittest.loader._FailedTest)\nRan {} in 0.1s\n"


@pytest.mark.parametrize(
    ("command", "output", "code", "expected"),
    [
        (SYMPY, "=== tests finished: 0 passed, in 0.00 seconds ===", 0, True),
        (SYMPY, "=== tests finished: 3 passed, 1 failed, in 1.20 seconds ===", 1, False),
        (SYMPY, "=== tests finished: 0 passed, 1 exceptions, in 1.20 seconds ===", 1, False),
        (DJANGO, "Ran 0 tests in 0.000s\n\nOK", 0, True),
        (DJANGO, "TypeError: 'NoneType' object is not iterable", 1, True),
        (DJANGO, FAILED_IMPORT.format("1 test"), 1, True),
        (DJANGO, FAILED_IMPORT.format("9 tests"), 1, False),
        (DJANGO, "Ran 1 test in 0.1s\n\nOK", 0, False),
        (PYTEST, "ERROR: file or directory not found: x", 4, True),
        (PYTEST, "no tests ran in 0.01s", 5, True),
        (TOX, "1 failed", 1, False),
        (["make", "test"], "", 0, False),
    ],
)
def test_nothing_ran(command: list[str], output: str, code: int, expected: bool) -> None:
    assert nothing_ran(command, output, code) is expected
