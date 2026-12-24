"""The harness's prediction format: JSON Lines.

Only a run that ended in `submitted` sends its patch. mini-swe-agent submits nothing when it is
stopped, so the other configurations are scored the same way. The partial patch stays in the
run's summary and patch.diff.
"""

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
                "model_patch": s.patch if s.terminal_state == "submitted" else "",
            }
        )
        for s in sorted(summaries, key=lambda s: s.instance_id)
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8", newline="\n")
