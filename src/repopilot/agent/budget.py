"""Prices, cost arithmetic and limit checks. Holds no counters."""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

from repopilot.errors import ConfigError
from repopilot.schema import Limits, TerminalState, Totals, Usage


class Price(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input_per_mtok: float
    output_per_mtok: float
    cached_input_per_mtok: float


def load_price(path: Path, model_id: str) -> Price:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        entry = (data.get("models") or {}).get(model_id)
        if entry is None:
            raise ConfigError(f"no price for model {model_id!r} in {path}")
        return Price.model_validate(entry)
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        raise ConfigError(f"cannot load prices from {path}: {exc}") from exc


class Budget:
    def __init__(self, limits: Limits, price: Price) -> None:
        self.limits = limits
        self.price = price

    def cost(self, usage: Usage) -> float:
        p = self.price
        return (
            (usage.input_tokens - usage.cached_tokens) * p.input_per_mtok
            + usage.cached_tokens * p.cached_input_per_mtok
            + usage.output_tokens * p.output_per_mtok
        ) / 1_000_000

    def check(self, totals: Totals) -> TerminalState | None:
        limits = self.limits
        if totals.wall_s >= limits.max_wall_s:
            return "timeout"
        if totals.cost_usd >= limits.max_cost_usd:
            return "cost_limit"
        if totals.input_tokens >= limits.max_input_tokens:
            return "token_limit"
        if totals.steps >= limits.max_steps:
            return "step_limit"
        return None
