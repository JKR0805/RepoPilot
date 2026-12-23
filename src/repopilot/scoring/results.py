"""Parse harness reports. `resolved` comes from here and nowhere else."""

import json
from collections.abc import Sequence
from pathlib import Path

from repopilot.errors import RepoPilotError
from repopilot.schema import RunSummary


def read_report(path: Path) -> dict[str, bool]:
    """Instance -> resolved. Instances the harness could not evaluate are left out."""
    data = json.loads(path.read_text(encoding="utf-8"))
    try:
        unresolved = [*data["unresolved_ids"], *data["empty_patch_ids"]]
        resolved = dict.fromkeys(unresolved, False) | dict.fromkeys(data["resolved_ids"], True)
        unscored = {*data["error_ids"], *data["incomplete_ids"]}
    except KeyError as exc:
        raise RepoPilotError(f"unexpected report format in {path}: missing {exc}") from exc
    return {k: v for k, v in resolved.items() if k not in unscored}


def attach(summaries: Sequence[RunSummary], resolved: dict[str, bool]) -> list[RunSummary]:
    return [s.model_copy(update={"resolved": resolved.get(s.instance_id)}) for s in summaries]
