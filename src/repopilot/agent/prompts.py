"""Prompt files and their hashes."""

import hashlib
from pathlib import Path
from typing import Any

from repopilot.tools.selectors import hint_for

NUDGE = "Use a tool, or call finish."
PLAN_FIRST = "refused: plan_required (call write_plan first, then make this edit again)"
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


def reviewer_messages(system_file: Path, issue: str, patch: str) -> list[dict[str, Any]]:
    return [
        {"role": "system", "content": _read(system_file.parent / "reviewer.md")},
        {
            "role": "user",
            "content": f"<issue>\n{issue}\n</issue>\n\n<change>\n{patch}\n</change>",
        },
    ]


def review_findings(system_file: Path, findings: list[str]) -> str:
    text = _read(system_file.parent / "review_findings.md")
    return text.replace("{findings}", "\n\n".join(findings))


def broken_tests(names: list[str]) -> str:
    listed = "\n".join(f"- {name}" for name in names)
    return (
        "These tests pass on the original code and fail with your change. If one of them checks "
        "the very behaviour that the issue asks to change, it may be right that it fails."
        f"\n{listed}"
    )


def reviewer_said(problems: str) -> str:
    return (
        "A reviewer who saw only the issue and your diff, and could not run anything, reports the "
        f"following. It may be mistaken, so check it against the code.\n{problems}"
    )


def prompt_hashes(system_file: Path, review: bool = False) -> dict[str, str]:
    names = [system_file.name, "plan_request.md", "revise_request.md"]
    if review:
        names += ["reviewer.md", "review_findings.md"]
    return {
        name: hashlib.sha256((system_file.parent / name).read_bytes()).hexdigest() for name in names
    }
