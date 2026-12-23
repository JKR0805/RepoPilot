"""Run the unmodified official harness as a subprocess, without model credentials."""

import os
import secrets
import subprocess
import sys
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from repopilot.errors import RepoPilotError

_SECRET_PREFIXES = ("ANTHROPIC_", "OPENAI_", "AWS_", "GEMINI_", "OPENROUTER_", "AZURE_")


def unique_run_id(prefix: str) -> str:
    """The harness skips instances already reported under a run id, so never reuse one."""
    return f"{prefix}-{datetime.now(UTC):%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"


def scrubbed_env(environ: Mapping[str, str]) -> dict[str, str]:
    return {
        key: value
        for key, value in environ.items()
        if not (key.upper().endswith("_API_KEY") or key.upper().startswith(_SECRET_PREFIXES))
    }


def harness_argv(
    dataset_id: str,
    split: str,
    predictions_path: str,
    run_id: str,
    instance_ids: list[str],
    max_workers: int,
    report_dir: Path,
    modal: bool,
) -> list[str]:
    argv = [sys.executable, "-m", "swebench.harness.run_evaluation"]
    argv += ["--dataset_name", dataset_id, "--split", split]
    argv += ["--predictions_path", predictions_path, "--run_id", run_id]
    argv += ["--max_workers", str(max_workers), "--report_dir", str(report_dir)]
    argv += ["--instance_ids", *instance_ids]
    if modal:
        argv += ["--modal", "true"]
    return argv


def report_path(report_dir: Path, model_name: str, run_id: str) -> Path:
    return report_dir / f"{model_name.replace('/', '__')}.{run_id}.json"


def run_evaluation(
    dataset_id: str,
    predictions_path: str,
    run_id: str,
    instance_ids: list[str],
    max_workers: int,
    *,
    model_name: str,
    work_dir: Path,
    split: str = "test",
    modal: bool = False,
) -> Path:
    """`predictions_path` may be the harness keyword 'gold'."""
    work_dir = work_dir.resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    if predictions_path != "gold":
        predictions_path = str(Path(predictions_path).resolve())
    argv = harness_argv(
        dataset_id, split, predictions_path, run_id, instance_ids, max_workers, work_dir, modal
    )
    report = report_path(work_dir, model_name, run_id)
    report.unlink(missing_ok=True)
    done = subprocess.run(argv, cwd=work_dir, env=scrubbed_env(os.environ))
    if done.returncode != 0 or not report.exists():
        raise RepoPilotError(f"harness failed (exit {done.returncode}); no report at {report}")
    return report
