import pytest
from helpers import make_summary

from repopilot.analysis.compare import cost_per_resolved, mcnemar, resolved_rate
from repopilot.analysis.summary import markdown_table


def test_wilson() -> None:
    rate, low, high = resolved_rate([True] * 25 + [False] * 25)
    assert rate == 0.5
    assert (round(low, 3), round(high, 3)) == (0.366, 0.634)


def test_mcnemar() -> None:
    a = {f"i{n}": n < 2 for n in range(10)}
    b = {f"i{n}": n >= 2 for n in range(10)}
    result = mcnemar(a, b)
    assert (result["b01"], result["b10"]) == (8, 2)
    assert result["p"] == pytest.approx(0.109, abs=0.001)
    assert mcnemar(a, a)["p"] == 1.0


def test_cost_per_resolved_and_table() -> None:
    rows = [make_summary("a", resolved=True, cost=0.2), make_summary("b", resolved=False, cost=0.4)]
    assert cost_per_resolved(rows) == pytest.approx(0.6)
    assert cost_per_resolved(rows[1:]) is None
    table = markdown_table(rows)
    assert "50.0%" in table and "submitted 2" in table
    assert "not scored" in markdown_table([make_summary("c")])
