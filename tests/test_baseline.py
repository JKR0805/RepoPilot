import json
from pathlib import Path

from repopilot.scoring.baseline import load_baseline


def test_import(tmp_path: Path) -> None:
    patch = "diff --git a/x.py b/x.py\n--- a/x.py\n+++ b/x.py\n@@ -1 +1 @@\n-a\n+b\n"
    preds = {"i-1": {"instance_id": "i-1", "model_name_or_path": "m", "model_patch": patch}}
    (tmp_path / "preds.json").write_text(json.dumps(preds))
    (tmp_path / "i-1").mkdir()
    usage = {"prompt_tokens": 10, "completion_tokens": 2}
    trajectory = {
        "info": {
            "exit_status": "LimitsExceeded",
            "model_stats": {"instance_cost": 0.5, "api_calls": 40},
            "config": {"agent": {"step_limit": 40}},
        },
        "messages": [{"extra": {"response": {"usage": usage}, "timestamp": 100.0}}],
    }
    (tmp_path / "i-1" / "i-1.traj.json").write_text(json.dumps(trajectory))
    (summary,) = load_baseline(tmp_path)
    assert (summary.terminal_state, summary.files_changed) == ("step_limit", ["x.py"])
    assert (summary.totals.steps, summary.totals.input_tokens, summary.totals.cost_usd) == (
        40,
        10,
        0.5,
    )
