"""Docker-backed fixtures: a fixture repository built inside a real container."""

from collections.abc import Iterator

import pytest
from helpers import OPS, TEST_OPS

from repopilot.sandbox.docker_sandbox import DockerSandbox
from repopilot.schema import Limits, Task

IMAGE = "python:3.11-bookworm"
WORKDIR = "/testbed"


def _image_available() -> bool:
    try:
        import docker

        client = docker.from_env()
        client.ping()
        client.images.get(IMAGE)
    except Exception:
        return False
    return True


@pytest.fixture(scope="session")
def docker_image() -> str:
    if not _image_available():
        pytest.skip(f"Docker daemon or image {IMAGE} unavailable (docker pull {IMAGE})")
    return IMAGE


@pytest.fixture
def box(docker_image: str) -> Iterator[DockerSandbox]:
    sandbox = DockerSandbox.start(docker_image, Limits(), workdir=WORKDIR)
    files = {"calc/__init__.py": "", "calc/ops.py": OPS, "tests/test_ops.py": TEST_OPS}
    files |= {"conftest.py": "", ".gitignore": "__pycache__/\n.pytest_cache/\n"}
    for name, text in files.items():
        sandbox.write_file(f"{WORKDIR}/{name}", text.encode())
    for args in (
        ["init", "-q"],
        ["add", "-A"],
        ["-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-qm", "base"],
    ):
        assert sandbox.exec(["git", *args], WORKDIR, 60).exit_code == 0
    yield sandbox
    sandbox.close()


@pytest.fixture
def box_task(box: DockerSandbox) -> Task:
    head = box.exec(["git", "rev-parse", "HEAD"], WORKDIR, 30).out.strip()
    return Task(
        instance_id="calc__add-docker",
        repo="local/calc",
        base_commit=head,
        problem_statement="add is wrong",
        image_ref=IMAGE,
        # the plain image has no pytest and no network, so run the assertion directly
        test_command=["python", "-c", "from calc.ops import add; assert add(2, 3) == 5"],
        source="custom",
    )
