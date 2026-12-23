"""Intervals and paired tests."""

import math
from collections.abc import Sequence
from typing import Any

from scipy.stats import binom

from repopilot.schema import RunSummary

Z = 1.959964


def resolved_rate(xs: Sequence[bool]) -> tuple[float, float, float]:
    """(rate, low, high) with the Wilson 95% interval."""
    n = len(xs)
    if n == 0:
        return 0.0, 0.0, 1.0
    p = sum(xs) / n
    denom = 1 + Z**2 / n
    centre = (p + Z**2 / (2 * n)) / denom
    half = Z * math.sqrt(p * (1 - p) / n + Z**2 / (4 * n**2)) / denom
    return p, max(centre - half, 0.0), min(centre + half, 1.0)


def mcnemar(a: dict[str, bool], b: dict[str, bool]) -> dict[str, Any]:
    shared = sorted(a.keys() & b.keys())
    b01 = sum(b[i] and not a[i] for i in shared)
    b10 = sum(a[i] and not b[i] for i in shared)
    n = b01 + b10
    p = min(1.0, 2 * float(binom.cdf(min(b01, b10), n, 0.5))) if n else 1.0
    return {"n": len(shared), "b01": b01, "b10": b10, "p": p}


def cost_per_resolved(summaries: Sequence[RunSummary]) -> float | None:
    resolved = sum(s.resolved is True for s in summaries)
    return sum(s.totals.cost_usd for s in summaries) / resolved if resolved else None
