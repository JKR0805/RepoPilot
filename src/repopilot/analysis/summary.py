"""CSV of every run and a Markdown table per configuration."""

import collections
import csv
import math
import statistics
from collections.abc import Sequence
from pathlib import Path

from repopilot.analysis.compare import cost_per_resolved, resolved_rate
from repopilot.schema import RunSummary

_HEADER = (
    "| configuration | n | scored | resolved (95% interval) | mean cost | cost per resolved "
    "| median steps | p50 wall s | p95 wall s | terminal states |"
)


def load_summaries(run_dir: Path) -> list[RunSummary]:
    return [
        RunSummary.model_validate_json(path.read_text(encoding="utf-8"))
        for path in sorted(run_dir.glob("*/summary.json"))
    ]


def _percentile(values: list[float], q: float) -> float:
    """Nearest rank."""
    ordered = sorted(values)
    return ordered[max(math.ceil(q * len(ordered)) - 1, 0)]


def markdown_table(summaries: Sequence[RunSummary]) -> str:
    groups: dict[str, list[RunSummary]] = collections.defaultdict(list)
    for s in summaries:
        groups[s.config_name].append(s)
    lines = [_HEADER, "|" + "---|" * 10]
    for name, rows in sorted(groups.items()):
        scored = [s.resolved for s in rows if s.resolved is not None]
        rate = "not scored"
        if scored:
            p, low, high = resolved_rate(scored)
            rate = f"{p:.1%} ({low:.1%} to {high:.1%})"
        per = cost_per_resolved(rows)
        walls = [s.totals.wall_s for s in rows]
        states = collections.Counter(s.terminal_state for s in rows)
        cells = [
            name,
            str(len(rows)),
            str(len(scored)),
            rate,
            f"${statistics.mean(s.totals.cost_usd for s in rows):.4f}",
            "n/a" if per is None else f"${per:.4f}",
            f"{statistics.median(s.totals.steps for s in rows):g}",
            f"{_percentile(walls, 0.5):.0f}",
            f"{_percentile(walls, 0.95):.0f}",
            ", ".join(f"{k} {v}" for k, v in sorted(states.items())),
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def write_report(run_dir: Path) -> str:
    summaries = load_summaries(run_dir)
    report = run_dir / "report"
    report.mkdir(parents=True, exist_ok=True)
    rows = []
    for s in summaries:
        row = s.model_dump(exclude={"patch", "totals"}) | s.totals.model_dump()
        rows.append({k: ";".join(v) if isinstance(v, list) else v for k, v in row.items()})
    with (report / "runs.csv").open("w", encoding="utf-8", newline="") as handle:
        if rows:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    table = markdown_table(summaries) if summaries else "no runs\n"
    (report / "summary.md").write_text(table, encoding="utf-8")
    return table
