import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import analyze_same_ending as script  # noqa: E402


@pytest.mark.parametrize(
    ("p", "b1", "b0", "low", "high", "said"),
    [
        (0.01, 20, 5, 0.02, 0.13, "B1 is better"),
        (0.01, 5, 20, -0.13, -0.02, "B0-E is better"),
        (0.04, 12, 3, 0.01, 0.09, "B1 is better, by less than 10 points"),
        (0.60, 9, 7, -0.03, 0.05, "about equal"),
        (0.20, 20, 12, -0.02, 0.10, "undecided"),
        (0.20, 12, 20, -0.10, 0.02, "undecided"),
    ],
)
def test_reading(p, b1, b0, low, high, said):
    assert script.reading(p, b1, b0, low, high) == said


def write(root, arm, task, resolved, *, warned=False, forced=False, state="submitted", end=True):
    folder = root / arm / task / task
    folder.mkdir(parents=True)
    totals = {"steps": 10, "wall_s": 60, "input_tokens": 1000}
    summary = {"resolved": resolved, "terminal_state": state, "totals": totals}
    (folder / "summary.json").write_text(json.dumps(summary))
    if arm == "b1":
        events = [{"kind": "model_request", "payload": {"must_call": "finish"} if forced else {}}]
        if warned:
            events.append({"kind": "notice", "payload": {"text": "[about 9 steps left. Finish]"}})
        (folder / "trace.jsonl").write_text("\n".join(map(json.dumps, events)))
        return
    raw = root / "raw" / task / task
    raw.mkdir(parents=True)
    info = {"ending": {"warnings": 3 if warned else 0, "forced": forced}} if end else {}
    (raw / f"{task}.traj.json").write_text(json.dumps({"info": info}))


def run(root, monkeypatch, *more):
    (root / "s.txt").write_text("\n".join(f"a__b-{i}" for i in range(4)) + "\n")
    folders = [f"--b0e={root / 'b0e'}", f"--b0e-raw={root / 'raw'}", f"--b1={root / 'b1'}"]
    monkeypatch.setattr(sys, "argv", ["x", f"--sample={root / 's.txt'}", *folders, *more])
    script.main()


def test_counts(tmp_path, monkeypatch, capsys):
    write(tmp_path, "b0e", "a__b-0", True, warned=True, forced=True)
    write(tmp_path, "b0e", "a__b-1", False, warned=True, state="step_limit")
    write(tmp_path, "b0e", "a__b-2", True)
    write(tmp_path, "b1", "a__b-0", True)
    write(tmp_path, "b1", "a__b-1", True, warned=True, forced=True)
    write(tmp_path, "b1", "a__b-2", False, warned=True)
    run(tmp_path, monkeypatch, "--excluded", "a__b-3")
    main_score, described = capsys.readouterr().out.split("Description only")
    assert "B0-E: 2 resolved" in main_score and "B1: 2 resolved" in main_score
    assert "only B1 1, only B0-E 1" in main_score and "undecided" in main_score
    assert "B0-E: 1 resolved" in described and "B1: 1 resolved" in described
    assert "Reading" not in described
    assert "B0-E: warned 2, of which resolved 1" in described
    assert "B0-E: forced 1, of which resolved 1" in described
    assert "B1: warned 2, of which resolved 1" in described


@pytest.mark.parametrize("gap", ["unscored", "fault", "plain", "absent"])
def test_nothing_is_shown_before_the_end(tmp_path, monkeypatch, capsys, gap):
    for i in range(4):
        write(tmp_path, "b0e", f"a__b-{i}", True, end=not (gap == "plain" and i == 3))
        if gap == "absent" and i == 3:
            continue
        state = "model_error" if gap == "fault" and i == 3 else "submitted"
        write(tmp_path, "b1", f"a__b-{i}", None if gap == "unscored" else True, state=state)
    with pytest.raises(SystemExit, match="no scores shown"):
        run(tmp_path, monkeypatch)
    assert capsys.readouterr().out == ""
