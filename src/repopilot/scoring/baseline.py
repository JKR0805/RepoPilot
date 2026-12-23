"""Turn a mini-swe-agent output directory into run summaries, so B0 is scored like B1 and B2."""

import json
from pathlib import Path
from typing import Any

from repopilot.errors import RepoPilotError
from repopilot.review.checks import parse_patch
from repopilot.schema import RunSummary, TerminalState, Totals
from repopilot.tools.guards import is_test_path

CONFIG_NAME = "b0-mini-swe-agent"


def _terminal(exit_status: str, api_calls: int, step_limit: int) -> TerminalState:
    if exit_status == "Submitted":
        return "submitted"
    if exit_status == "LimitsExceeded":
        return "step_limit" if 0 < step_limit <= api_calls else "cost_limit"
    if exit_status == "TimeExceeded":
        return "timeout"
    if exit_status == "RepeatedFormatError":
        return "gave_up"
    return "model_error"


def _tokens(messages: list[dict[str, Any]]) -> tuple[int, int, int]:
    used = [0, 0, 0]
    for message in messages:
        usage = ((message.get("extra") or {}).get("response") or {}).get("usage") or {}
        details = usage.get("prompt_tokens_details") or {}
        used[0] += usage.get("prompt_tokens") or 0
        used[1] += usage.get("completion_tokens") or 0
        used[2] += details.get("cached_tokens") or 0
    return used[0], used[1], used[2]


def _wall(messages: list[dict[str, Any]]) -> float:
    stamps = [t for m in messages if (t := (m.get("extra") or {}).get("timestamp"))]
    return float(max(stamps) - min(stamps)) if stamps else 0.0


def load_baseline(output_dir: Path) -> list[RunSummary]:
    try:
        preds = json.loads((output_dir / "preds.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RepoPilotError(f"cannot read preds.json in {output_dir}: {exc}") from exc
    summaries = []
    for instance_id, prediction in sorted(preds.items()):
        path = output_dir / instance_id / f"{instance_id}.traj.json"
        if not path.exists():
            raise RepoPilotError(f"missing trajectory for {instance_id}")
        trajectory = json.loads(path.read_text(encoding="utf-8"))
        info = trajectory.get("info", {})
        stats = info.get("model_stats", {})
        messages = trajectory.get("messages", [])
        calls = int(stats.get("api_calls", 0))
        limit = int(info.get("config", {}).get("agent", {}).get("step_limit", 0))
        patch = prediction.get("model_patch") or ""
        changes = parse_patch(patch)
        tokens_in, tokens_out, cached = _tokens(messages)
        if calls and not tokens_in:
            raise RepoPilotError(f"{instance_id}: {calls} model calls but no recorded token usage")
        summaries.append(
            RunSummary(
                instance_id=instance_id,
                config_name=CONFIG_NAME,
                model_id=prediction.get("model_name_or_path", ""),
                terminal_state=_terminal(info.get("exit_status", ""), calls, limit),
                patch=patch,
                files_changed=[c.path for c in changes],
                lines_added=sum(c.added for c in changes),
                lines_removed=sum(c.removed for c in changes),
                test_files_touched=[c.path for c in changes if is_test_path(c.path)],
                review_flags=[],
                totals=Totals(
                    steps=calls,
                    input_tokens=tokens_in,
                    output_tokens=tokens_out,
                    cached_tokens=cached,
                    cost_usd=float(stats.get("instance_cost", 0.0)),
                    wall_s=_wall(messages),
                ),
                resumed=False,
            )
        )
    return summaries
