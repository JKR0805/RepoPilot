"""The analysis of decision 26: the baseline against one RepoPilot configuration, paired by task.

It prints nothing about scores until every task is scored, excluded or named with --missing.
"""

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from statistics import median
from typing import Any

from repopilot.analysis.compare import Z, mcnemar, resolved_rate
from repopilot.tasks.sample import read_instances

MARGIN = 0.10
FAULTS = {"model_error", "sandbox_error"}


def paired_interval(only_b1: int, only_b0: int, n: int) -> tuple[float, float]:
    """95% interval of B1's rate minus B0's: Wald after adding 0.5 to each cell (Agresti-Min)."""
    b, c, m = only_b1 + 0.5, only_b0 + 0.5, n + 2
    diff = (b - c) / m
    half = Z * math.sqrt(b + c - (b - c) ** 2 / m) / m
    return diff - half, diff + half


def reading(p: float, only_b1: int, only_b0: int, low: float) -> str:
    said = []
    if p < 0.05:
        said.append("B1 is better" if only_b1 > only_b0 else "B0 is better")
    if low > -MARGIN:
        said.append(f"B1 is less than {MARGIN:.0%} of tasks behind B0")
    return "; ".join(said) or "undecided"


def report(title: str, b0: dict[str, bool], b1: dict[str, bool]) -> None:
    n = len(b0)
    test = mcnemar(b0, b1)
    low, high = paired_interval(test["b01"], test["b10"], n)
    print(f"\n{title} ({n} tasks)")
    for name, arm in (("B0", b0), ("B1", b1)):
        rate, lo, hi = resolved_rate(list(arm.values()))
        print(f"  {name}: {sum(arm.values())} resolved, {rate:.1%} (95% {lo:.1%} to {hi:.1%})")
    print(f"  only B1 {test['b01']}, only B0 {test['b10']}, exact McNemar p = {test['p']:.4f}")
    diff = (test["b01"] - test["b10"]) / n
    print(f"  B1 minus B0: {diff:+.1%} (95% {low:+.1%} to {high:+.1%})")
    print(f"  Reading: {reading(test['p'], test['b01'], test['b10'], low)}")


def load(folder: Path, task: str) -> dict[str, Any] | None:
    path = folder / task / task / "summary.json"
    if not path.exists():
        return None
    summary: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    scored = summary["resolved"] in (True, False) and summary["terminal_state"] not in FAULTS
    return summary if scored else None


def was_forced(folder: Path, task: str) -> bool:
    lines = (folder / task / task / "trace.jsonl").read_text(encoding="utf-8").splitlines()
    events = map(json.loads, lines)
    return any(e["kind"] == "model_request" and "must_call" in e["payload"] for e in events)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--b0", type=Path, required=True)
    parser.add_argument("--b1", type=Path, required=True)
    parser.add_argument("--excluded", nargs="*", default=[], help="failed the official-fix check")
    parser.add_argument("--missing", nargs="*", default=[], help="could not be finished")
    args = parser.parse_args()

    every = read_instances(args.sample).ids
    left_out = {*args.excluded, *args.missing}
    if unknown := left_out - set(every):
        raise SystemExit(f"not in the sample: {sorted(unknown)}")
    ids = [i for i in every if i not in left_out]
    runs: dict[str, dict[str, dict[str, Any]]] = {"B0": {}, "B1": {}}
    for name, folder in (("B0", args.b0), ("B1", args.b1)):
        for task in ids:
            if summary := load(folder, task):
                runs[name][task] = summary
    if any(len(arm) < len(ids) for arm in runs.values()):
        done = {name: len(arm) for name, arm in runs.items()}
        raise SystemExit(f"not finished, no scores shown: {done} of {len(ids)}")

    print(f"Sample {len(every)}; excluded {sorted(args.excluded)}; missing {sorted(args.missing)}")
    b0, b1 = ({i: arm[i]["resolved"] is True for i in ids} for arm in runs.values())
    forced = [i for i in ids if was_forced(args.b1, i)]
    report("Main score: B1 as configured", b0, b1)
    print(f"\nForced finishes: {len(forced)}, of which resolved: {sum(b1[i] for i in forced)}")
    report(
        "Second score: forced B1 runs count as unresolved",
        b0,
        {**b1, **dict.fromkeys(forced, False)},
    )
    print()
    for name, arm in runs.items():
        total = [s["totals"] for s in arm.values()]
        print(
            f"{name}: {dict(Counter(s['terminal_state'] for s in arm.values()))}, median steps "
            f"{median(t['steps'] for t in total)}, median minutes "
            f"{median(t['wall_s'] for t in total) / 60:.1f}, input tokens "
            f"{sum(t['input_tokens'] for t in total) / 1e6:.1f}M"
        )


if __name__ == "__main__":
    main()
