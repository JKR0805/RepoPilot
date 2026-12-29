"""Prices, cost arithmetic and limit checks. Holds no counters."""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

from repopilot.errors import ConfigError
from repopilot.schema import Limits, TerminalState, Totals, Usage

NOTICE_STEPS = 10
NOTICE_SECONDS = 300
LAST_STEPS = 3
LAST_SECONDS = 120
NOTICE_TOKENS = 0.1
# a finished run that is sent back must not be lost to a limit
REVISE_STEPS = 8
REVISE_SECONDS = 300
REVISE_TOKENS = 600_000
REVIEW_SECONDS = 420
FINISH_NOW = (
    "If your change is in place, call finish now: a run that does not finish scores nothing"
)
FINISH_NEXT = (
    "Make no more checks. If you have changed the code, your next call must be finish: "
    "otherwise the change is lost"
)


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

    def notice(self, totals: Totals) -> str:
        """What to tell the model when little is left; empty while there is enough."""
        steps, seconds, tokens = self._left(totals)
        left = []
        if steps <= NOTICE_STEPS:
            left.append(f"{steps} steps")
        if seconds <= NOTICE_SECONDS:
            left.append(f"{max(int(seconds // 60), 0)} minutes")
        if tokens <= self.limits.max_input_tokens * NOTICE_TOKENS:
            left.append(f"{max(tokens, 0)} input tokens")
        last = steps <= LAST_STEPS or seconds <= LAST_SECONDS
        advice = FINISH_NEXT if last else FINISH_NOW
        return f"[about {' and '.join(left)} left. {advice}]" if left else ""

    def last_step(self, totals: Totals) -> bool:
        """The next model call is the last one the step limit allows."""
        return self._left(totals)[0] == 1

    def nearly_spent(self, totals: Totals) -> bool:
        """Too little is left to act on a review."""
        steps, seconds, _ = self._left(totals)
        return steps < 3 or seconds < 60

    def review_seconds(self, totals: Totals) -> float:
        """How long a review may take and still leave time to act on it."""
        return min(self._left(totals)[1] - REVISE_SECONDS, REVIEW_SECONDS)

    def room_to_revise(self, totals: Totals) -> bool:
        """Enough is left to fix a change after a review, and to finish."""
        steps, seconds, tokens = self._left(totals)
        return steps >= REVISE_STEPS and seconds >= REVISE_SECONDS and tokens >= REVISE_TOKENS

    def _left(self, totals: Totals) -> tuple[int, float, int]:
        limits = self.limits
        return (
            limits.max_steps - totals.steps,
            limits.max_wall_s - totals.wall_s,
            limits.max_input_tokens - totals.input_tokens,
        )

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
