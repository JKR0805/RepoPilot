"""What a tool implementation receives and returns."""

from dataclasses import dataclass

from repopilot.sandbox.base import ExecResult, Sandbox
from repopilot.schema import AgentConfig, Task
from repopilot.tools.guards import resolve_path


@dataclass(frozen=True)
class ToolContext:
    sandbox: Sandbox
    task: Task
    config: AgentConfig
    base_tree: str

    def resolve(self, path: str) -> str:
        return resolve_path(self.task.workdir, path, self.sandbox)

    def relative(self, path: str) -> str:
        if path == self.task.workdir:
            return "."
        return path.removeprefix(self.task.workdir.rstrip("/") + "/")

    def run(self, argv: list[str], timeout_s: int | None = None) -> ExecResult:
        limit = timeout_s if timeout_s is not None else self.config.limits.tool_timeout_s
        return self.sandbox.exec(argv, self.task.workdir, limit)


@dataclass(frozen=True)
class Outcome:
    output: str
    exit_status: int | None = None
