"""Read a JSONL trace. A half-written final line (killed process) is ignored."""

import json
from pathlib import Path

from pydantic import ValidationError

from repopilot.schema import Totals, TraceEvent


def parse(data: bytes) -> tuple[list[TraceEvent], int]:
    """Return the complete events and the byte length they occupy."""
    events: list[TraceEvent] = []
    good = 0
    for line in data.splitlines(keepends=True):
        if not line.endswith(b"\n"):
            break
        try:
            # json first: pydantic's own parser rejects lone surrogates
            events.append(TraceEvent.model_validate(json.loads(line)))
        except (ValueError, ValidationError):
            break
        good += len(line)
    return events, good


def read(path: Path) -> list[TraceEvent]:
    return parse(path.read_bytes())[0]


def summarise(events: list[TraceEvent]) -> Totals:
    return events[-1].totals.model_copy() if events else Totals()
