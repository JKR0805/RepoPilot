"""Sandbox protocol. `argv` is always a list; no shell string is built from model input."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ExecResult:
    exit_code: int
    stdout: bytes
    stderr: bytes
    timed_out: bool
    duration_ms: int

    @property
    def out(self) -> str:
        return self.stdout.decode("utf-8", errors="replace")

    @property
    def err(self) -> str:
        return self.stderr.decode("utf-8", errors="replace")


class Sandbox(Protocol):
    def exec(self, argv: list[str], cwd: str, timeout_s: int) -> ExecResult: ...

    def read_file(self, path: str) -> bytes:
        """Raise FileNotFoundError if `path` is not a regular file."""
        ...

    def write_file(self, path: str, data: bytes) -> None: ...

    def close(self) -> None: ...
