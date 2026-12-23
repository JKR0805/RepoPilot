from pathlib import Path

import pytest
from helpers import Tools, make_repo, make_task

from repopilot.sandbox.local_sandbox import LocalSandbox
from repopilot.schema import Task


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path / "repo")


@pytest.fixture
def sandbox(repo: Path) -> LocalSandbox:
    return LocalSandbox(repo)


@pytest.fixture
def task(repo: Path) -> Task:
    return make_task(repo)


@pytest.fixture
def tools(sandbox: LocalSandbox, task: Task) -> Tools:
    return Tools(sandbox, task)
