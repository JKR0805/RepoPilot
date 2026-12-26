"""Prompt files and their hashes."""

import hashlib
from pathlib import Path

from repopilot.tools.selectors import hint_for

NUDGE = "Use a tool, or call finish."
REPEATED = (
    "not run again: this is the same call as the one before it, and nothing has changed since. "
    "Do something different, or call finish if your change is complete. "
    "Repeating it will end the run."
)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def system_prompt(system_file: Path, workdir: str) -> str:
    return _read(system_file).replace("/testbed", workdir)


def task_statement(problem_statement: str) -> str:
    return f"Issue to resolve:\n\n<issue>\n{problem_statement}\n</issue>"


def test_names(test_command: list[str]) -> str:
    return f"For run_tests, {hint_for(test_command)}."


def plan_request(system_file: Path) -> str:
    return _read(system_file.parent / "plan_request.md")


def revise_request(system_file: Path, flags: list[str]) -> str:
    return _read(system_file.parent / "revise_request.md").replace("{flags}", ", ".join(flags))


def prompt_hashes(system_file: Path) -> dict[str, str]:
    names = [system_file.name, "plan_request.md", "revise_request.md"]
    return {
        name: hashlib.sha256((system_file.parent / name).read_bytes()).hexdigest() for name in names
    }
