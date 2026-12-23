from pathlib import Path

from repopilot.schema import Usage
from repopilot.trace import reader
from repopilot.trace.writer import TraceWriter


def test_sequence_and_round_trip(tmp_path: Path) -> None:
    writer = TraceWriter(tmp_path / "t.jsonl")
    writer.emit("start", "setup", {"a": "x" * 30000})
    writer.record_model_response(Usage(input_tokens=10, output_tokens=2), 0.5, "inspect", {})
    events = reader.read(writer.path)
    assert [e.seq for e in events] == [0, 1]
    assert len(events[0].payload["a"]) == 20000
    total = reader.summarise(events)
    assert (total.steps, total.input_tokens, total.cost_usd) == (1, 10, 0.5)


def test_reopen_continues_and_drops_half_line(tmp_path: Path) -> None:
    path = tmp_path / "t.jsonl"
    first = TraceWriter(path)
    first.record_model_response(Usage(input_tokens=10), 0.25, "inspect", {})
    with path.open("ab") as handle:
        handle.write(b'{"seq": 1, "ts"')
    assert len(reader.read(path)) == 1
    again = TraceWriter.reopen(path)
    again.record_model_response(Usage(input_tokens=5), 0.25, "inspect", {})
    events = reader.read(path)
    assert [e.seq for e in events] == [0, 1]
    assert (again.totals.steps, again.totals.input_tokens, again.totals.cost_usd) == (2, 15, 0.5)
    assert again.totals.wall_s >= events[0].totals.wall_s


def test_surrogates_do_not_break_the_trace(tmp_path: Path) -> None:
    writer = TraceWriter(tmp_path / "t.jsonl")
    writer.emit("error", "x", {"text": "bad \udcff"})
    assert len(reader.read(writer.path)) == 1
