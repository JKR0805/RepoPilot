from pathlib import Path

import pytest
from helpers import (
    HAPPY,
    PRICE,
    CrashingSandbox,
    ScriptedModel,
    SimulatedCrash,
    make_config,
)

from repopilot.agent.orchestrator import run_task
from repopilot.sandbox.docker_sandbox import DockerSandbox
from repopilot.schema import Limits, Task

pytestmark = pytest.mark.docker


def test_bytes_and_mode_preserved(box: DockerSandbox) -> None:
    box.exec(["chmod", "755", "calc/ops.py"], "/testbed", 30)
    data = b"caf\xe9\r\n\x00end"
    box.write_file("/testbed/calc/ops.py", data)
    assert box.read_file("/testbed/calc/ops.py") == data
    assert box.exec(["stat", "-c", "%a", "calc/ops.py"], "/testbed", 30).out.strip() == "755"
    with pytest.raises(FileNotFoundError):
        box.read_file("/testbed/nope")


def test_full_run_and_resume(box: DockerSandbox, box_task: Task, tmp_path: Path) -> None:
    with pytest.raises(SimulatedCrash):
        run_task(
            box_task,
            make_config(),
            ScriptedModel(HAPPY),
            CrashingSandbox(box),
            tmp_path / "run",
            PRICE,
        )
    summary = run_task(
        box_task, make_config(), ScriptedModel(HAPPY), box, tmp_path / "run", PRICE, resume=True
    )
    assert summary and summary.terminal_state == "submitted" and summary.resumed
    assert summary.files_changed == ["calc/ops.py"]
    assert (summary.lines_added, summary.lines_removed) == (1, 1)
    assert "new mode" not in summary.patch


def test_live_container_is_reused(docker_image: str) -> None:
    name = "repopilot-test-reuse"
    first = DockerSandbox.start(docker_image, Limits(), name=name, workdir="/")
    try:
        first.write_file("/tmp/marker", b"x")
        again = DockerSandbox.start(docker_image, Limits(), name=name, workdir="/", reuse=True)
        assert again.read_file("/tmp/marker") == b"x"
    finally:
        first.close()


def test_conda_activation_does_not_see_the_command(box: DockerSandbox) -> None:
    """conda's activate script rejects arguments; a sourced script inherits "$@"."""
    fake = b'[ "$#" -eq 0 ] || echo "activate got: $*" >&2\nconda() { export ACTIVE="$2"; }\n'
    box.write_file("/opt/miniconda3/bin/activate", fake)
    result = box.exec(["bash", "-c", 'echo "$ACTIVE" "$1"', "x", "a b;c"], "/testbed", 30)
    assert (result.out, result.err) == ("testbed a b;c\n", "")


def test_fresh_start_discards_a_leftover_container(docker_image: str) -> None:
    name = "repopilot-test-leftover"
    first = DockerSandbox.start(docker_image, Limits(), name=name, workdir="/")
    second = None
    try:
        first.write_file("/tmp/marker", b"dirty")
        second = DockerSandbox.start(docker_image, Limits(), name=name, workdir="/")
        with pytest.raises(FileNotFoundError):
            second.read_file("/tmp/marker")
    finally:
        first.close()
        if second:
            second.close()


def test_command_longer_than_the_client_default(box: DockerSandbox) -> None:
    result = box.exec(["sleep", "75"], "/testbed", 120)
    assert result.exit_code == 0 and not result.timed_out
