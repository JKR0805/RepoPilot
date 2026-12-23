"""One container per task: no network, no mounts, no capabilities, bounded resources."""

import atexit
import contextlib
import io
import posixpath
import tarfile
import time
from typing import Any

from repopilot.errors import SandboxError
from repopilot.sandbox.base import ExecResult
from repopilot.schema import Limits

# SWE-bench images keep the project interpreter in a conda env that a bare `exec`
# does not activate. The script is fixed; arguments are passed as "$@", never
# interpolated into it.
# A sourced script inherits "$@", so the command is set aside while conda activates.
_ACTIVATE = (
    'if [ -f /opt/miniconda3/bin/activate ]; then cmd=("$@"); set --; '
    ". /opt/miniconda3/bin/activate; conda activate testbed; "
    'set -- "${cmd[@]}"; fi; '
    'exec "$@"'
)
_ENV = {"LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
_SETUP_TIMEOUT_S = 60


def _docker_errors() -> tuple[type[Exception], ...]:
    """docker-py lets transport failures through as `requests` exceptions."""
    from docker.errors import DockerException
    from requests.exceptions import RequestException

    return DockerException, RequestException


class DockerSandbox:
    def __init__(self, container: Any, limits: Limits) -> None:
        self.container = container
        self.limits = limits
        self._closed = False
        atexit.register(self.close)

    @classmethod
    def start(
        cls,
        image_ref: str,
        limits: Limits,
        name: str | None = None,
        workdir: str = "/testbed",
        reuse: bool = False,
    ) -> "DockerSandbox":
        """Start a clean container. Pass `reuse` only to resume: a container left by a killed
        run holds its edits, and a fresh run would take them for the starting state."""
        import docker
        from docker.errors import NotFound

        try:
            # one API call lasts as long as the command it runs
            client = docker.from_env(timeout=max(limits.test_timeout_s, limits.tool_timeout_s) + 60)
            if name:
                try:
                    old = client.containers.get(name)
                except NotFound:
                    pass
                else:
                    live = old.status == "running" and old.attrs["Config"]["Image"] == image_ref
                    if reuse and live:
                        return cls(old, limits)
                    old.remove(force=True)
            container = client.containers.run(
                image_ref,
                command=["sleep", "infinity"],
                name=name,
                detach=True,
                init=True,
                network_mode="none",
                mem_limit="4g",
                memswap_limit="4g",
                nano_cpus=2_000_000_000,
                pids_limit=512,
                cap_drop=["ALL"],
                security_opt=["no-new-privileges"],
                environment=dict(_ENV),
            )
        except _docker_errors() as exc:
            raise SandboxError(f"cannot start {image_ref}: {exc}") from exc
        sandbox = cls(container, limits)
        sandbox.exec(
            ["git", "config", "--global", "--add", "safe.directory", workdir], "/", _SETUP_TIMEOUT_S
        )
        return sandbox

    def exec(self, argv: list[str], cwd: str, timeout_s: int) -> ExecResult:
        wrapped = ["timeout", "-s", "KILL", str(timeout_s), "bash", "-c", _ACTIVATE, "bash", *argv]
        start = time.monotonic()
        try:
            code, (out, err) = self.container.exec_run(wrapped, workdir=cwd, demux=True)
        except _docker_errors() as exc:
            raise SandboxError(f"exec failed: {exc}") from exc
        elapsed = time.monotonic() - start
        if code is None:
            raise SandboxError("exec returned no exit code")
        timed_out = code in (124, 137) and elapsed >= timeout_s * 0.95
        return ExecResult(code, out or b"", err or b"", timed_out, int(elapsed * 1000))

    def read_file(self, path: str) -> bytes:
        if self.exec(["test", "-f", path], "/", _SETUP_TIMEOUT_S).exit_code != 0:
            raise FileNotFoundError(path)
        result = self.exec(["cat", "--", path], "/", self.limits.tool_timeout_s)
        if result.exit_code != 0:
            raise SandboxError(f"cannot read {path}: {result.err.strip()[:200]}")
        return result.stdout

    def write_file(self, path: str, data: bytes) -> None:
        parent, name = posixpath.split(path)
        made = self.exec(["mkdir", "-p", "--", parent], "/", _SETUP_TIMEOUT_S)
        if made.exit_code != 0:
            raise SandboxError(f"cannot create {parent}: {made.err.strip()[:200]}")
        # keep the existing mode and owner, or the patch would show a mode change
        mode, uid, gid = 0o644, 0, 0
        stat = self.exec(["stat", "-c", "%a %u %g", "--", path], "/", _SETUP_TIMEOUT_S)
        if stat.exit_code == 0:
            m, u, g = stat.out.split()
            mode, uid, gid = int(m, 8), int(u), int(g)
        info = tarfile.TarInfo(name)
        info.size, info.mode, info.uid, info.gid = len(data), mode, uid, gid
        info.mtime = int(time.time())
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w") as archive:
            archive.addfile(info, io.BytesIO(data))
        try:
            ok = self.container.put_archive(parent, buffer.getvalue())
        except _docker_errors() as exc:
            raise SandboxError(f"cannot write {path}: {exc}") from exc
        if not ok:
            raise SandboxError(f"cannot write {path}")

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        with contextlib.suppress(*_docker_errors()):
            self.container.remove(force=True)
        atexit.unregister(self.close)
