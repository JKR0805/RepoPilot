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


def test_missing_model_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "p.yaml"
    path.write_text("models: {}\n")
    with pytest.raises(ConfigError):
        load_price(path, "nope/model")
