import pytest
from helpers import Tools


def test_fails_before_fix_passes_after(tools: Tools) -> None:
    before = tools("run_tests", selectors=["tests/test_ops.py"])
    assert before.exit_status == 1 and before.output.startswith("exit status 1")
    tools("apply_edit", path="calc/ops.py", old="a - b", new="a + b")
    after = tools("run_tests", selectors=["tests"])
    assert after.exit_status == 0, after.output


def test_no_tests_ran_is_not_a_pass(tools: Tools) -> None:
    result = tools("run_tests", selectors=["tests/absent.py"])
    assert result.ok and result.output.startswith("NO TESTS RAN")


def test_whole_suite_is_refused_without_running(tools: Tools) -> None:
    result = tools("run_tests")
    assert result.rejected_reason == "selectors_required" and "file path" in result.output
    assert tools.spy.calls == []


def test_invalid_selector_not_executed(tools: Tools) -> None:
    result = tools("run_tests", selectors=["-k foo"])
    assert result.rejected_reason == "invalid_selector"
    assert tools.spy.calls == []


def test_a_single_string_is_one_selector(tools: Tools) -> None:
    result = tools("run_tests", selectors="tests/test_ops.py")
    assert result.ok and "tests/test_ops.py" in result.output


def test_a_single_string_is_still_checked(tools: Tools) -> None:
    result = tools("run_tests", selectors="-k foo")
    assert result.rejected_reason == "invalid_selector"
    assert tools.spy.calls == []


@pytest.mark.parametrize("text", ["[a.py, b.py]", ' ["a.py"]'])
def test_a_list_written_as_text_is_refused(tools: Tools, text: str) -> None:
    result = tools("run_tests", selectors=text)
    assert result.rejected_reason.startswith("invalid_arguments")
    assert "valid list" in result.output
    assert tools.spy.calls == []
