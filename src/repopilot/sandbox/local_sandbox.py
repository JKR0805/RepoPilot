"""Unsandboxed subprocess execution. For unit tests only."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from repopilot.errors import SandboxError
from repopilot.sandbox.base import ExecResult

_SECRET_MARKERS = ("API_KEY", "TOKEN", "SECRET", "PASSWORD")


class LocalSandbox:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def _env(self) -> dict[str, str]:
        env = {
            k: v for k, v in os.environ.items() if not any(m in k.upper() for m in _SECRET_MARKERS)
        }
        env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return env

    def exec(self, argv: list[str], cwd: str, timeout_s: int) -> ExecResult:
        start = time.monotonic()
        try:
            proc = subprocess.Popen(
                argv,
                cwd=cwd,
                env=self._env(),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
            )
        except OSError as exc:
            raise SandboxError(f"cannot run {argv[0]}: {exc}") from exc
        timed_out = False
        try:
            out, err = proc.communicate(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(proc.pid, signal.SIGKILL)
            out, err = proc.communicate()
        duration = int((time.monotonic() - start) * 1000)
        return ExecResult(proc.returncode, out, err, timed_out, duration)

    def read_file(self, path: str) -> bytes:
        target = Path(path)
        if not target.is_file():
            raise FileNotFoundError(path)
        return target.read_bytes()

    def write_file(self, path: str, data: bytes) -> None:
        target = Path(path)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        except OSError as exc:
            raise SandboxError(f"cannot write {path}: {exc}") from exc

    def close(self) -> None:
        return None
