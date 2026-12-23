import json
from pathlib import Path

from helpers import make_summary

from repopilot.scoring.predictions import write_predictions
from repopilot.scoring.results import attach, read_report
from repopilot.scoring.run_harness import harness_argv, report_path, scrubbed_env


def test_format_and_empty_patch(tmp_path: Path) -> None:
    write_predictions(
        [make_summary("b", patch=""), make_summary("a", patch="d")], "m", tmp_path / "p"
    )
    lines = [json.loads(x) for x in (tmp_path / "p").read_text().splitlines()]
    assert lines == [
        {"instance_id": "a", "model_name_or_path": "m", "model_patch": "d"},
        {"instance_id": "b", "model_name_or_path": "m", "model_patch": ""},
    ]


def test_report_parsing_leaves_errors_unscored(tmp_path: Path) -> None:
    report = {
        "resolved_ids": ["a"],
        "unresolved_ids": ["b"],
        "empty_patch_ids": ["c"],
        "error_ids": ["d"],
        "incomplete_ids": [],
    }
    (tmp_path / "r.json").write_text(json.dumps(report))
    resolved = read_report(tmp_path / "r.json")
    assert resolved == {"a": True, "b": False, "c": False}
    scored = attach([make_summary("a"), make_summary("d")], resolved)
    assert [s.resolved for s in scored] == [True, None]


def test_harness_gets_no_model_keys(tmp_path: Path) -> None:
    env = scrubbed_env(
        {"PATH": "p", "ANTHROPIC_API_KEY": "k", "X_API_KEY": "k", "MODAL_TOKEN_ID": "t"}
    )
    assert env == {"PATH": "p", "MODAL_TOKEN_ID": "t"}
    argv = harness_argv("d", "dev", "p.jsonl", "r", ["a", "b"], 2, tmp_path, modal=True)
    assert argv[argv.index("--instance_ids") + 1 : -2] == ["a", "b"] and argv[-1] == "true"
    assert report_path(tmp_path, "org/m", "r").name == "org__m.r.json"
