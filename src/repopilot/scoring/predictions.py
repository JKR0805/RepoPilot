"""The harness's prediction format: JSON Lines."""

import json
from collections.abc import Sequence
from pathlib import Path

from repopilot.schema import RunSummary


def write_predictions(summaries: Sequence[RunSummary], model_name: str, path: Path) -> None:
    lines = [
        json.dumps(
            {
                "instance_id": s.instance_id,
                "model_name_or_path": model_name,
                "model_patch": s.patch,
            }
        )
        for s in sorted(summaries, key=lambda s: s.instance_id)
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8", newline="\n")
