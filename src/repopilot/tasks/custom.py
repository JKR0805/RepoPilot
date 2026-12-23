"""Local tasks from custom_tasks/*.yaml. Their checks live elsewhere and are never read here."""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

from repopilot.errors import ConfigError
from repopilot.schema import Task


class CustomTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instance_id: str
    repo_path: str | None = None
    image_ref: str | None = None
    base_commit: str
    problem_statement: str
    test_command: list[str]
    workdir: str = "/testbed"


def load_custom(folder: Path) -> list[Task]:
    tasks = []
    for path in sorted(folder.glob("*.yaml")):
        try:
            item = CustomTask.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        except (yaml.YAMLError, ValidationError) as exc:
            raise ConfigError(f"bad custom task {path}: {exc}") from exc
        if (item.repo_path is None) == (item.image_ref is None):
            raise ConfigError(f"{path}: give exactly one of repo_path or image_ref")
        repo_path = str((folder / item.repo_path).resolve()) if item.repo_path else None
        tasks.append(
            Task(
                instance_id=item.instance_id,
                repo=repo_path or item.instance_id,
                base_commit=item.base_commit,
                problem_statement=item.problem_statement,
                image_ref=item.image_ref or "local",
                workdir=repo_path or item.workdir,
                test_command=item.test_command,
                source="custom",
            )
        )
    return tasks
