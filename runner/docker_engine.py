import json
import os
import selectors
import shutil
import subprocess
import tempfile
import time
from uuid import uuid4

MAX_FRAME = 64 * 1024
CASE_WALL_SECONDS = 4.5


class SandboxUnavailable(Exception):
    pass


class CaseTimeout(Exception):
    pass


class FrameTooLarge(Exception):
    pass


class DockerSandbox:
    def __init__(self, image: str, profile: str):
        if profile not in {"cgroup", "process"}:
            raise SandboxUnavailable("unknown sandbox profile")
        executable = shutil.which("docker")
        if executable is None:
            raise SandboxUnavailable("Docker CLI not available")
        self.config = tempfile.TemporaryDirectory(prefix="thinkfirst-docker-")
        socket_address = os.environ.get("THINKFIRST_DOCKER_HOST", "unix:///var/run/docker.sock")
        if not socket_address.startswith("unix:///"):
            raise SandboxUnavailable("a local Unix Docker socket is required")
        self.docker = [executable, "--config", self.config.name, "--host", socket_address]
        self.profile = profile
        self.available = False
        self.env = {"PATH": os.environ.get("PATH", os.defpath)}
        self.image_id = self.command("image", "inspect", "--format", "{{.Id}}", image).decode().strip()
        if not self.image_id.startswith("sha256:"):
            raise SandboxUnavailable("sandbox image not found")

    def command(self, *args: str) -> bytes:
        try:
            result = subprocess.run(
                [*self.docker, *args], check=True, capture_output=True, timeout=10, env=self.env
            )
        except (OSError, subprocess.SubprocessError) as error:
            raise SandboxUnavailable(f"Docker {args[0]} failed") from error
        return result.stdout

    def check(self) -> dict:
        self.available = False
        result = self.container("probe", b"")
        indicators = ("file_denied", "network_denied", "process_denied", "memory_denied")
        if not all(result.get(key) is True for key in indicators):
            raise SandboxUnavailable("container isolation probe failed")
        if result.get("cpu_seconds") != 2 or result.get("uid") != 65532:
            raise SandboxUnavailable("container user or CPU time limit is invalid")
        self.available = True
        return result

    def execute(self, code: str, function: str, args: list, trace: bool) -> dict:
        if not self.available:
            raise SandboxUnavailable("isolation qualification is unavailable")
        raw = json.dumps(
            {"code": code, "function": function, "args": args, "trace": trace}, ensure_ascii=False
        ).encode()
        start = time.monotonic()
        try:
            return self.container("run", raw)
        except (CaseTimeout, FrameTooLarge) as error:
            status = "timeout" if isinstance(error, CaseTimeout) else "output_limit"
            return {
                "status": status, "actual": None, "stdout": "", "error": None,
                "elapsed_ms": round((time.monotonic() - start) * 1000, 3),
                "steps": [], "trace_truncated": False,
            }

    def container(self, mode: str, payload: bytes) -> dict:
        name = f"thinkfirst-job-{uuid4().hex}"
        args = [
            "create", "--name", name, "--label", "org.thinkfirst.sandbox=true",
            "--interactive", "--pull=never", "--log-driver=none", "--network=none",
            "--ipc=none", "--read-only", "--user=65532:65532", "--cap-drop=ALL",
            "--security-opt=no-new-privileges", "--cgroupns=private",
        ]
        if self.profile == "cgroup":
            args += ["--cpus=0.5", "--memory=128m", "--memory-swap=128m", "--pids-limit=32"]
        created = False
        try:
            self.command(*args, self.image_id, mode, self.profile)
            created = True
            raw, code = self.attach(name, payload)
            if code in {137, 152} and mode == "run":
                if self.command("inspect", "--format", "{{.State.OOMKilled}}", name).strip() == b"true":
                    return {
                        "status": "memory_limit", "actual": None, "stdout": "", "error": None,
                        "elapsed_ms": None, "steps": [], "trace_truncated": False,
                    }
                raise CaseTimeout
            if code:
                raise SandboxUnavailable("sandbox worker exited without a result")
            try:
                result = json.loads(raw)
            except (UnicodeError, ValueError) as error:
                raise SandboxUnavailable("invalid sandbox response") from error
            if type(result) is not dict:
                raise SandboxUnavailable("invalid sandbox response")
            return result
        finally:
            if created:
                self.remove(name)
            else:
                # A timed-out create could have reached Docker even when the CLI did not return.
                try:
                    self.command("inspect", name)
                except SandboxUnavailable:
                    pass
                else:
                    self.remove(name)

    def remove(self, name: str) -> None:
        try:
            self.command("rm", "-f", name)
        except SandboxUnavailable:
            self.available = False
            raise

    def attach(self, name: str, payload: bytes) -> tuple[bytes, int]:
        deadline = time.monotonic() + CASE_WALL_SECONDS
        process = subprocess.Popen(
            [*self.docker, "start", "--attach", "--interactive", name],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env=self.env,
        )
        try:
            assert process.stdin is not None and process.stdout is not None
            received = bytearray()
            pending = memoryview(payload)
            with selectors.DefaultSelector() as ready:
                ready.register(process.stdout, selectors.EVENT_READ)
                if pending:
                    os.set_blocking(process.stdin.fileno(), False)
                    ready.register(process.stdin, selectors.EVENT_WRITE)
                else:
                    process.stdin.close()
                while ready.get_map():
                    wait = deadline - time.monotonic()
                    if wait <= 0:
                        raise CaseTimeout
                    for key, flag in ready.select(wait):
                        if flag == selectors.EVENT_WRITE:
                            try:
                                pending = pending[os.write(key.fd, pending[:4096]):]
                            except BrokenPipeError:
                                pending = pending[len(pending):]
                            if not pending:
                                ready.unregister(key.fileobj)
                                key.fileobj.close()
                        else:
                            chunk = os.read(key.fd, 8192)
                            if not chunk:
                                ready.unregister(key.fileobj)
                            received.extend(chunk)
                            if len(received) > MAX_FRAME:
                                raise FrameTooLarge
            try:
                return bytes(received), process.wait(timeout=max(0.01, deadline - time.monotonic()))
            except subprocess.TimeoutExpired as error:
                raise CaseTimeout from error
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            if process.stdin:
                process.stdin.close()
            if process.stdout:
                process.stdout.close()
