"""The analysis of decision 27: B0-E (the baseline with B1's ending) against B1 version 5.

It prints nothing about scores or end states until every task is scored, excluded or named with
--missing.
"""

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import median
from typing import Any

from analyze_b0_b1 import load, paired_interval, was_forced

from repopilot.analysis.compare import mcnemar, resolved_rate
from repopilot.tasks.sample import read_instances

MARGIN = 0.10


def reading(p: float, only_b1: int, only_b0: int, low: float, high: float) -> str:
    better = ("B1 is better" if only_b1 > only_b0 else "B0-E is better") if p < 0.05 else ""
    close = low > -MARGIN and high < MARGIN
    if better and close:
        return f"{better}, by less than 10 points"
    return better or ("about equal" if close else "undecided")


def report(title: str, b0: dict[str, bool], b1: dict[str, bool], read: bool) -> None:
    n = len(b0)
    test = mcnemar(b0, b1)
    low, high = paired_interval(test["b01"], test["b10"], n)
    print(f"\n{title} ({n} tasks)")
    for name, arm in (("B0-E", b0), ("B1", b1)):
        rate, lo, hi = resolved_rate(list(arm.values()))
        print(f"  {name}: {sum(arm.values())} resolved, {rate:.1%} (95% {lo:.1%} to {hi:.1%})")
    print(f"  only B1 {test['b01']}, only B0-E {test['b10']}")
    diff = (test["b01"] - test["b10"]) / n
    print(f"  B1 minus B0-E: {diff:+.1%} (95% {low:+.1%} to {high:+.1%})")
    if read:
        print(f"  exact McNemar p = {test['p']:.4f}")
        print(f"  Reading: {reading(test['p'], test['b01'], test['b10'], low, high)}")


def baseline_ending(raw: Path, task: str) -> dict[str, Any] | None:
    path = raw / task / task / f"{task}.traj.json"
    ending: dict[str, Any] | None = json.loads(path.read_text(encoding="utf-8"))["info"].get(
        "ending"
    )
    return ending


def was_warned(folder: Path, task: str) -> bool:
    lines = (folder / task / task / "trace.jsonl").read_text(encoding="utf-8").splitlines()
    events = map(json.loads, lines)
    return any(e["kind"] == "notice" and " left. " in e["payload"].get("text", "") for e in events)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--b0e", type=Path, required=True)
    parser.add_argument("--b0e-raw", type=Path, required=True, help="mini-swe-agent's own output")
    parser.add_argument("--b1", type=Path, required=True)
    parser.add_argument("--excluded", nargs="*", default=[], help="failed the official-fix check")
    parser.add_argument("--missing", nargs="*", default=[], help="could not be finished")
    args = parser.parse_args()

    every = read_instances(args.sample).ids
    left_out = {*args.excluded, *args.missing}
    if unknown := left_out - set(every):
        raise SystemExit(f"not in the sample: {sorted(unknown)}")
    ids = [i for i in every if i not in left_out]
    folders = {"B0-E": args.b0e, "B1": args.b1}
    runs = {name: {i: s for i in ids if (s := load(f, i))} for name, f in folders.items()}
    if any(len(arm) < len(ids) for arm in runs.values()):
        done = {name: len(arm) for name, arm in runs.items()}
        raise SystemExit(f"not finished, no scores shown: {done} of {len(ids)}")
    endings = {i: baseline_ending(args.b0e_raw, i) for i in ids}
    if plain := [i for i, e in endings.items() if e is None]:
        raise SystemExit(f"{len(plain)} baseline runs are not B0-E, no scores shown: {plain[:3]}")

    print(f"Sample {len(every)}; excluded {sorted(args.excluded)}; missing {sorted(args.missing)}")
    b0, b1 = ({i: arm[i]["resolved"] is True for i in ids} for arm in runs.values())
    report("Main score: both as configured", b0, b1, read=True)

    forced = {
        "B0-E": {i for i, e in endings.items() if e and e["forced"]},
        "B1": {i for i in ids if was_forced(args.b1, i)},
    }
    warned = {
        "B0-E": {i for i, e in endings.items() if e and e["warnings"]},
        "B1": {i for i in ids if was_warned(args.b1, i)},
    }
    report(
        "Description only: forced runs of both count as unresolved",
        {i: ok and i not in forced["B0-E"] for i, ok in b0.items()},
        {i: ok and i not in forced["B1"] for i, ok in b1.items()},
        read=False,
    )
    print()
    for name, scores in (("B0-E", b0), ("B1", b1)):
        for word, group in (("warned", warned[name]), ("forced", forced[name])):
            print(f"{name}: {word} {len(group)}, of which resolved {sum(scores[i] for i in group)}")
        total = [s["totals"] for s in runs[name].values()]
        print(
            f"{name}: {dict(Counter(s['terminal_state'] for s in runs[name].values()))}, "
            f"median steps {median(t['steps'] for t in total)}, median minutes "
            f"{median(t['wall_s'] for t in total) / 60:.1f}, input tokens "
            f"{sum(t['input_tokens'] for t in total) / 1e6:.1f}M"
        )
    failed = {i: e["collect_error"] for i, e in endings.items() if e and "collect_error" in e}
    print(f"\nB0-E runs whose change could not be read (check their logs): {failed or 'none'}")


if __name__ == "__main__":
    main()
