import pytest
from helpers import (
    Tools,
    make_config,
)

from repopilot.sandbox.docker_sandbox import DockerSandbox
from repopilot.schema import Limits, Task, ToolCall
from repopilot.tools.registry import ToolRegistry

pytestmark = pytest.mark.docker


def sh(box: DockerSandbox, script: str, timeout_s: int = 30):  # type: ignore[no-untyped-def]
    return box.exec(["bash", "-c", script], "/testbed", timeout_s)


def test_no_network(box: DockerSandbox) -> None:
    code = "import socket; socket.create_connection(('1.1.1.1', 443), 5)"
    result = box.exec(["python", "-c", code], "/testbed", 30)
    assert result.exit_code != 0 and "Network is unreachable" in result.err


def test_no_host_credentials(docker_image: str, monkeypatch: pytest.MonkeyPatch) -> None:
    names = ["ANTHROPIC_API_KEY", "OPENAI_API_KEY", "HF_TOKEN", "MODAL_TOKEN_SECRET"]
    for name in names:
        monkeypatch.setenv(name, "sk-sentinel")
    box = DockerSandbox.start(docker_image, Limits(), workdir="/")
    try:
        dump = sh_root(box, "cat /proc/1/environ; env").out
    finally:
        box.close()
    assert "sk-sentinel" not in dump
    assert not any(name in dump for name in names)


def sh_root(box: DockerSandbox, script: str):  # type: ignore[no-untyped-def]
    return box.exec(["bash", "-c", script], "/", 30)


def test_no_mounts_no_capabilities(box: DockerSandbox) -> None:
    box.container.reload()
    assert box.container.attrs["Mounts"] == []
    assert box.container.attrs["HostConfig"]["NetworkMode"] == "none"
    assert "CapEff:\t0000000000000000" in sh(box, "cat /proc/self/status").out
    assert "NoNewPrivs:\t1" in sh(box, "cat /proc/self/status").out
    assert sh(box, "ls /var/run/docker.sock").exit_code != 0


def test_tools_refuse_to_leave_workspace(box: DockerSandbox, box_task: Task) -> None:
    registry = ToolRegistry(box, box_task, make_config())
    sh(box, "ln -s /etc link")
    for path, reason in [
        ("../etc/passwd", "outside_workspace"),
        ("/etc/evil", "outside_workspace"),
        ("link/evil", "symlink_escape"),
        (".git/config", "git_internal"),
    ]:
        call = ToolCall(
            call_id="1", tool="apply_edit", arguments={"path": path, "old": "", "new": "x"}
        )
        assert registry.execute(call).rejected_reason == reason
    assert sh(box, "test -e /etc/evil").exit_code != 0


def test_timeout(box: DockerSandbox) -> None:
    result = box.exec(["sleep", "10"], "/testbed", 2)
    assert result.timed_out and result.duration_ms < 8000


def test_process_limit(box: DockerSandbox) -> None:
    result = sh(box, "for i in $(seq 1 700); do sleep 5 & done; wait", 60)
    assert "Resource temporarily unavailable" in result.err


def test_memory_limit(box: DockerSandbox) -> None:
    result = box.exec(
        ["python", "-c", "x = bytearray(6 * 1024**3); x[::4096] = x[::4096]"], "/testbed", 60
    )
    assert result.exit_code != 0


def test_tools_in_container(box: DockerSandbox, box_task: Task) -> None:
    tools = Tools(box, box_task)  # type: ignore[arg-type]
    assert "calc/ops.py" in tools("list_files").output
    assert "calc/ops.py:1:" in tools("find_symbol", name="add").output
    assert tools("run_tests", selectors=["tests"]).exit_status == 1
    assert tools("apply_edit", path="calc/ops.py", old="a - b", new="a + b").ok
    assert tools("run_tests", selectors=["tests"]).exit_status == 0
    diff = tools("show_diff").output
    assert "+    return a + b" in diff and "mode" not in diff


def test_script_runs_contained_and_leaves_no_change(box: DockerSandbox, box_task: Task) -> None:
    tools = Tools(box, box_task)  # type: ignore[arg-type]
    assert tools("apply_edit", path="calc/ops.py", old="a - b", new="a + b").ok
    code = (
        "import socket, subprocess\n"
        "open('calc/ops.py', 'w').write('broken')\n"
        "open('tests/test_ops.py', 'w').write('')\n"
        "open('stray.txt', 'w').write('x')\n"
        "print(subprocess.run(['id', '-u'], capture_output=True, text=True).stdout)\n"
        "socket.create_connection(('1.1.1.1', 443), 5)\n"
    )
    result = tools("run_python", code=code)
    assert "Network is unreachable" in result.output and "were undone" in result.output
    assert "a + b" in box.read_file("/testbed/calc/ops.py").decode()
    assert "def test_add" in box.read_file("/testbed/tests/test_ops.py").decode()
    assert sh(box, "test -e stray.txt").exit_code != 0


def test_script_timeout_still_undoes_changes(box: DockerSandbox, box_task: Task) -> None:
    tools = Tools(box, box_task, limits=Limits(tool_timeout_s=3))  # type: ignore[arg-type]
    code = "import time\nopen('stray.txt', 'w').write('x')\ntime.sleep(30)"
    result = tools("run_python", code=code)
    assert result.output.startswith("timed out") and "were undone" in result.output
    assert sh(box, "test -e stray.txt").exit_code != 0
