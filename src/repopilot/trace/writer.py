"""Append-only trace. The writer owns the running totals: the source of truth for spend."""

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repopilot.schema import Totals, TraceEvent, TraceKind, Usage
from repopilot.trace import reader

MAX_PAYLOAD_CHARS = 20_000


def _clip(value: Any) -> Any:
    if isinstance(value, str):
        return value[:MAX_PAYLOAD_CHARS]
    if isinstance(value, dict):
        return {k: _clip(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clip(v) for v in value]
    return value


class TraceWriter:
    def __init__(self, path: Path, start: Totals | None = None, seq: int = 0) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._totals = start or Totals()
        self._wall_before = self._totals.wall_s
        self._started = time.monotonic()
        self._seq = seq
        if start is None:
            path.write_bytes(b"")

    @classmethod
    def reopen(cls, path: Path) -> "TraceWriter":
        if not path.exists():
            return cls(path)
        data = path.read_bytes()
        events, good = reader.parse(data)
        if good < len(data):
            with path.open("r+b") as handle:
                handle.truncate(good)
        seq = events[-1].seq + 1 if events else 0
        return cls(path, reader.summarise(events), seq)

    @property
    def totals(self) -> Totals:
        wall = self._wall_before + (time.monotonic() - self._started)
        return self._totals.model_copy(update={"wall_s": wall})

    def emit(self, kind: TraceKind, state: str, payload: dict[str, Any]) -> None:
        event = TraceEvent(
            seq=self._seq,
            ts=datetime.now(UTC).isoformat(),
            state=state,
            kind=kind,
            payload=_clip(payload),
            totals=self.totals,
        )
        # ensure_ascii keeps lone surrogates from untrusted text writable
        line = json.dumps(event.model_dump(mode="python"), ensure_ascii=True) + "\n"
        with self.path.open("ab") as handle:
            handle.write(line.encode("ascii"))
        self._seq += 1

    def record_model_response(
        self, usage: Usage, cost: float, state: str, payload: dict[str, Any]
    ) -> None:
        t = self._totals
        t.steps += 1
        t.input_tokens += usage.input_tokens
        t.output_tokens += usage.output_tokens
        t.cached_tokens += usage.cached_tokens
        t.cost_usd += cost
        self.emit("model_response", state, {**payload, "usage": usage.model_dump(), "cost": cost})
