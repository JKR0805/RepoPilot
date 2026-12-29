"""A review by the same model in a new conversation that holds only the issue and the change."""

import re

from repopilot.schema import ModelTurn

MAX_PATCH_CHARS = 60_000
_VERDICT = re.compile(r"\b(ACCEPT|REVISE)\b")
_VERDICT_LINE = re.compile(r"^\W*(?:ACCEPT|REVISE)\W*$", re.M)


def problems(turn: ModelTurn) -> str | None:
    """What the reviewer objects to, or None if it accepts or gives no usable answer."""
    verdicts = _VERDICT.findall(turn.text)
    if not verdicts or verdicts[-1] == "ACCEPT":
        return None
    return _VERDICT_LINE.sub("", turn.text).strip() or None
