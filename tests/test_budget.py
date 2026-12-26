from pathlib import Path

import pytest

from repopilot.agent.budget import Budget, Price, load_price
from repopilot.errors import ConfigError
from repopilot.schema import Limits, Totals, Usage

PRICE = Price(input_per_mtok=2.0, output_per_mtok=10.0, cached_input_per_mtok=0.2)


def test_cost_with_cached_tokens() -> None:
    usage = Usage(input_tokens=1_000_000, cached_tokens=400_000, output_tokens=100_000)
    assert Budget(Limits(), PRICE).cost(usage) == pytest.approx(2.28)


def test_precedence() -> None:
    budget = Budget(Limits(), PRICE)
    everything = Totals(steps=99, input_tokens=10**7, cost_usd=9, wall_s=9999)
    assert budget.check(everything) == "timeout"
    assert budget.check(everything.model_copy(update={"wall_s": 0})) == "cost_limit"
    no_cost = everything.model_copy(update={"wall_s": 0, "cost_usd": 0})
    assert budget.check(no_cost) == "token_limit"
    assert budget.check(Totals(steps=40)) == "step_limit"
    assert budget.check(Totals(steps=39)) is None


def test_notice_only_when_little_is_left() -> None:
    budget = Budget(Limits(max_steps=60), PRICE)
    assert budget.notice(Totals(steps=49, wall_s=1499, input_tokens=1_700_000)) == ""
    assert "10 steps left" in budget.notice(Totals(steps=50))
    assert "finish now" in budget.notice(Totals(steps=56))
    assert "next call must be finish" in budget.notice(Totals(steps=57))
    assert "next call must be finish" in budget.notice(Totals(wall_s=1700))
    assert "5 minutes left" in budget.notice(Totals(wall_s=1500))
    assert "input tokens left" in budget.notice(Totals(input_tokens=1_900_000))
    assert not budget.nearly_spent(Totals(steps=57))
    assert budget.nearly_spent(Totals(steps=58)) and budget.nearly_spent(Totals(wall_s=1750))


def test_missing_model_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "p.yaml"
    path.write_text("models: {}\n")
    with pytest.raises(ConfigError):
        load_price(path, "nope/model")
