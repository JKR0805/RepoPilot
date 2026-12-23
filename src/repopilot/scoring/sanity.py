"""Harness check: gold patches must all resolve, empty patches must not.

The harness reads gold patches itself (`--predictions_path gold`), so no code in this
package ever loads them. Nothing here imports from `agent/`.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from repopilot.scoring.results import read_report
from repopilot.scoring.run_harness import run_evaluation, unique_run_id


@dataclass(frozen=True)
class SanityResult:
    gold_unresolved: list[str]
    empty_resolved: list[str]

    @property
    def ok(self) -> bool:
        return not self.gold_unresolved and not self.empty_resolved


def run_sanity(
    dataset_id: str,
    split: str,
    instance_ids: list[str],
    work_dir: Path,
    max_workers: int,
    modal: bool = False,
) -> SanityResult:
    work_dir.mkdir(parents=True, exist_ok=True)
    empty = work_dir / "empty.jsonl"
    empty.write_text(
        "".join(
            json.dumps({"instance_id": i, "model_name_or_path": "empty", "model_patch": ""}) + "\n"
            for i in instance_ids
        ),
        encoding="utf-8",
    )
    reports = {
        name: read_report(
            run_evaluation(
                dataset_id,
                source,
                unique_run_id(f"sanity-{name}"),
                instance_ids,
                max_workers,
                model_name=name,
                work_dir=work_dir,
                split=split,
                modal=modal,
            )
        )
        for name, source in (("gold", "gold"), ("empty", str(empty)))
    }
    return SanityResult(
        gold_unresolved=[i for i in instance_ids if reports["gold"].get(i) is not True],
        empty_resolved=[i for i in instance_ids if reports["empty"].get(i) is not False],
    )
