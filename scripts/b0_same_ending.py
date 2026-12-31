"""B0-E (decision 27): mini-swe-agent with RepoPilot's step warnings and forced finish.

Runs in the mini-swe-agent environment and takes the arguments of `mini-extra swebench`:

    ~/.venvs/mini/bin/python scripts/b0_same_ending.py --subset ... -c configs/b0_overrides.yaml ...

The installed package is not edited: the batch runner's agent class is replaced in memory.
"""

import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from minisweagent.exceptions import Submitted
from minisweagent.run.benchmarks import swebench
from minisweagent.run.benchmarks.utils.common import ProgressTrackingAgent

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from repopilot.tools.guards import is_test_path  # noqa: E402

# The points at which B1 is warned (repopilot.agent.budget).
NOTICE_STEPS, NOTICE_SECONDS = 10, 300
LAST_STEPS, LAST_SECONDS = 3, 120
SUBMIT_NOW = (
    "If your change is in place, submit your patch now: a run that does not submit scores nothing. "
    "Creating patch.txt, checking it and submitting it are separate commands"
)
SUBMIT_NEXT = (
    "Make no more checks. If you have changed the code, your next commands must create patch.txt "
    "and submit it: otherwise the change is lost"
)

INDEX = ".git/b0e-index"  # apart from the model's own index
ATTRIBUTES = ".git/b0e-attributes"
GIT = [
    *("env", f"GIT_INDEX_FILE={INDEX}", "git"),
    *("-c", "core.fileMode=false", "-c", "core.hooksPath=/dev/null"),
    *("-c", "core.quotepath=false", "-c", "core.autocrlf=false"),
]
DIFF = ["diff", "--cached", "--no-renames", "--no-ext-diff", "--no-textconv"]


class CollectError(Exception):
    """The change could not be read from the workspace."""


def in_container(env: Any, argv: list[str], timeout: int = 300) -> bytes:
    """Standard output only, byte for byte."""
    where = [env.config.executable, "exec", "-w", env.config.cwd, env.container_id]
    try:
        done = subprocess.run([*where, *argv], capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise CollectError(f"{argv[-1]}: timed out") from exc
    if done.returncode != 0:
        raise CollectError(done.stderr.decode("utf-8", errors="replace").strip()[:300])
    return done.stdout


def snapshot(env: Any) -> str:
    """The workspace as a git tree. The model's index and history stay as they are."""
    in_container(env, ["rm", "-f", INDEX])
    in_container(env, [*GIT, "read-tree", "HEAD"])
    in_container(env, [*GIT, "add", "-A"])
    return in_container(env, [*GIT, "write-tree"]).decode().strip()


def wanted(status: str, path: str) -> bool:
    """Changes to known files, and new Python files below the root. No tests."""
    if is_test_path(path):
        return False
    return status != "A" or (path.endswith(".py") and "/" in path)


def collect(env: Any, base: str) -> str:
    """The patch from the snapshot `base` to the workspace as it is now."""
    snapshot(env)
    raw = in_container(env, [*GIT, *DIFF, "--name-status", "-z", base])
    fields = raw.decode("utf-8", errors="surrogateescape").split("\0")[:-1]
    paths = [p for s, p in zip(fields[::2], fields[1::2], strict=True) if wanted(s, p)]
    if not paths:
        return ""
    spec = [f":(literal){p}" for p in paths]
    patch = in_container(env, [*GIT, *DIFF, "--binary", base, "--", *spec])
    try:
        return patch.decode("utf-8")
    except UnicodeDecodeError:
        # other encodings cannot travel as JSON text; a binary patch is pure ASCII
        in_container(env, ["sh", "-c", f"echo '* -diff' > {ATTRIBUTES}"])
        binary = [*GIT, "-c", f"core.attributesFile={ATTRIBUTES}", *DIFF, "--binary"]
        return in_container(env, [*binary, base, "--", *spec]).decode("utf-8")


def notice(steps: int, seconds: float) -> str:
    """What to tell the model when little is left; empty while there is enough."""
    left = []
    if steps <= NOTICE_STEPS:
        left.append(f"{steps} steps")
    if seconds <= NOTICE_SECONDS:
        left.append(f"{max(int(seconds // 60), 0)} minutes")
    last = steps <= LAST_STEPS or seconds <= LAST_SECONDS
    advice = SUBMIT_NEXT if last else SUBMIT_NOW
    return f"[about {' and '.join(left)} left. {advice}]" if left else ""


class SameEndingAgent(ProgressTrackingAgent):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.ending: dict[str, Any] = {"warnings": 0, "forced": False}
        self.base = snapshot(self.env)
        self._start_time = time.time()  # the snapshot is not the model's time

    def execute_actions(self, message: dict) -> list[dict]:
        results = super().execute_actions(message)
        elapsed = time.time() - self._start_time
        note = notice(
            self.config.step_limit - self.n_calls, self.config.wall_time_limit_seconds - elapsed
        )
        if note and results:
            results[-1]["content"] += f"\n{note}"
            self.ending["warnings"] += 1
        return results

    def query(self) -> dict:
        # Only the step limit forces a submission. Time and cost do not, as in B1.
        if 0 < self.config.step_limit <= self.n_calls and (patch := self._change()):
            self.ending["forced"] = True
            extra = {"exit_status": "Submitted", "submission": patch, "forced": True}
            raise Submitted({"role": "exit", "content": patch, "extra": extra})
        return super().query()

    def _change(self) -> str:
        for _ in range(2):  # once more, in case the machine was only slow
            try:
                return collect(self.env, self.base)
            except CollectError as exc:
                error = str(exc)
        # A dead container is a machine fault and must stop the run as one. Otherwise the model
        # most likely broke the repository: nothing is submitted, and the run is named for a check.
        in_container(self.env, ["true"])
        self.ending["collect_error"] = error
        return ""

    def serialize(self, *extra_dicts: dict) -> dict:
        return super().serialize({"info": {"ending": self.ending}}, *extra_dicts)


def main() -> None:
    swebench.ProgressTrackingAgent = SameEndingAgent
    swebench.app()


if __name__ == "__main__":
    main()
