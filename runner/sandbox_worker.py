"""Trusted test harness. Only the sandbox image invokes this module."""

import ast
import builtins
import ctypes
import errno
import json
import os
import resource
import socket
import sys
import time

SOURCE = "<student>"
MEMORY_BYTES = 128 * 1024 * 1024
OUTPUT_BYTES = 16 * 1024
TRACE_BYTES = 12 * 1024
TRACE_STEPS = 80
INPUT_BYTES = 40 * 1024
CPU_SECONDS = 2
SAFE_NAMES = (
    "abs", "all", "any", "bool", "dict", "enumerate", "float", "int", "isinstance",
    "len", "list", "max", "min", "range", "reversed", "round", "set", "sorted",
    "str", "sum", "tuple", "zip", "Exception", "ValueError", "TypeError",
)
DENIED_SYSCALLS = (
    "open", "openat", "openat2", "creat", "socket", "socketpair", "connect", "bind",
    "listen", "accept", "accept4", "clone", "clone3", "fork", "vfork", "execve",
    "execveat", "ptrace", "process_vm_readv", "process_vm_writev", "io_uring_setup",
)
DISALLOWED = (ast.Import, ast.ImportFrom, ast.ClassDef, ast.AsyncFunctionDef)


class OutputLimit(Exception):
    pass


class StudentPolicyError(Exception):
    pass


class ProgramOutput:
    def __init__(self):
        self.parts = []
        self.size = 0

    def write(self, *values, sep=" ", end="\n"):
        for index, value in enumerate(values):
            if index:
                self.append(sep)
            self.append(str(value))
        self.append(end)

    def append(self, text):
        # Slice first so that encoding a very large string cannot allocate a second copy.
        remaining = OUTPUT_BYTES - self.size
        encoded = text[: remaining + 1].encode("utf-8", errors="replace")
        part = encoded[:remaining].decode("utf-8", errors="ignore")
        self.parts.append(part)
        self.size += len(part.encode("utf-8"))
        if len(encoded) > remaining or len(text) > remaining + 1:
            raise OutputLimit

    def read(self):
        return "".join(self.parts)


def _value(value, depth=0):
    """Copy small plain values without invoking user methods during tracing."""
    if value is None or type(value) is bool:
        return value
    if type(value) is int:
        return value if value.bit_length() <= 52 else "〈大型整數〉"
    if type(value) is str:
        return value[:72] + ("…" if len(value) > 72 else "")
    if type(value) in (list, tuple) and depth < 2:
        result = [_value(item, depth + 1) for item in value[:8]]
        if len(value) > 8:
            result.append("…")
        return result
    return "〈其他值〉"


class Trace:
    def __init__(self, enabled):
        self.steps = []
        self.size = 0
        self.truncated = False
        self.enabled = enabled

    def add(self, frame, kind, line=None, condition=None):
        if not self.enabled or self.truncated:
            return
        if len(self.steps) >= TRACE_STEPS:
            self.truncated = True
            return
        local = frame.f_locals
        variables = {
            name: _value(local[name])
            for name in list(local)[:16]
            if not name.startswith("_") and type(local[name]) in (int, str, list, bool, tuple)
        }
        depth = 0
        parent = frame.f_back
        while parent and parent.f_code.co_filename == SOURCE:
            depth += 1
            parent = parent.f_back
        step = {
            "line": line or frame.f_lineno, "event": kind, "function": frame.f_code.co_name,
            "depth": depth, "variables": variables, "condition": condition,
        }
        self.size += len(json.dumps(step, ensure_ascii=False).encode("utf-8"))
        if self.size > TRACE_BYTES:
            self.truncated = True
            return
        self.steps.append(step)

    def dispatch(self, frame, event, _arg):
        if frame.f_code.co_filename != SOURCE or frame.f_code.co_name == "<module>":
            return None
        if event in ("call", "line", "return"):
            self.add(frame, event)
        return self.dispatch

    def condition(self, line, value):
        outcome = bool(value)
        self.add(sys._getframe(1), "condition", line, outcome)
        return outcome

    def loop(self, line):
        self.add(sys._getframe(1), "loop", line)


class Instrument(ast.NodeTransformer):
    def visit_If(self, node):
        self.generic_visit(node)
        node.test = ast.copy_location(
            ast.Call(ast.Name("__track_condition__", ast.Load()), [ast.Constant(node.lineno), node.test], []),
            node.test,
        )
        return node

    def visit_For(self, node):
        self.generic_visit(node)
        self.track_loop(node)
        return node

    def visit_While(self, node):
        self.visit_If(node)
        self.track_loop(node)
        return node

    @staticmethod
    def track_loop(node):
        hook = ast.Expr(ast.Call(ast.Name("__track_loop__", ast.Load()), [ast.Constant(node.lineno)], []))
        node.body.insert(0, ast.copy_location(hook, node))


def set_limits():
    caps = {
        resource.RLIMIT_AS: MEMORY_BYTES,
        resource.RLIMIT_CPU: CPU_SECONDS,
        resource.RLIMIT_NPROC: 1,
        resource.RLIMIT_CORE: 0,
        resource.RLIMIT_FSIZE: 0,
        resource.RLIMIT_NOFILE: 32,
    }
    for item, maximum in caps.items():
        resource.setrlimit(item, (maximum, maximum))
        if resource.getrlimit(item) != (maximum, maximum):
            raise RuntimeError("resource limit was not applied")


def kernel_state(strict_cgroups):
    with open("/proc/self/status", encoding="ascii") as source:
        fields = dict(line.rstrip().split(":", 1) for line in source if ":" in line)
    with open("/proc/self/mountinfo", encoding="utf-8") as source:
        root_read_only = any(
            line.split()[4] == "/" and "ro" in line.split()[5].split(",") for line in source
        )
    if not (
        os.getuid() != 0 and int(fields["CapEff"].strip(), 16) == 0
        and fields["NoNewPrivs"].strip() == "1" and fields["Seccomp"].strip() == "2"
        and root_read_only
    ):
        raise RuntimeError("container policy is incomplete")
    if strict_cgroups:
        for name, limit in (("memory.max", MEMORY_BYTES), ("memory.swap.max", 0), ("pids.max", 32)):
            with open("/sys/fs/cgroup/" + name, encoding="ascii") as source:
                if int(source.read().strip()) > limit:
                    raise RuntimeError("cgroup limit was not applied")
        with open("/sys/fs/cgroup/cpu.max", encoding="ascii") as source:
            quota, period = (int(item) for item in source.read().split())
            if quota * 2 > period:
                raise RuntimeError("CPU quota was not applied")


def install_filter():
    seccomp = ctypes.CDLL("libseccomp.so.2")
    seccomp.seccomp_init.argtypes = [ctypes.c_uint32]
    seccomp.seccomp_init.restype = ctypes.c_void_p
    seccomp.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    seccomp.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    seccomp.seccomp_load.argtypes = [ctypes.c_void_p]
    seccomp.seccomp_release.argtypes = [ctypes.c_void_p]
    context = seccomp.seccomp_init(0x7FFF0000)  # SCMP_ACT_ALLOW. Docker's default profile still applies.
    if not context:
        raise RuntimeError("seccomp init failed")
    try:
        for name in DENIED_SYSCALLS:
            number = seccomp.seccomp_syscall_resolve_name(name.encode("ascii"))
            if number >= 0 and seccomp.seccomp_rule_add(context, 0x00050000 | errno.EPERM, number, 0):
                raise RuntimeError("seccomp rule failed")
        if seccomp.seccomp_load(context):
            raise RuntimeError("seccomp load failed")
    finally:
        seccomp.seccomp_release(context)


def _blocked(action):
    try:
        action()
    except PermissionError:
        return True
    return False


def _try_fork():
    pid = os.fork()
    if pid == 0:
        os._exit(0)
    os.waitpid(pid, 0)


def probe():
    try:
        bytearray(MEMORY_BYTES + 1024 * 1024)
    except MemoryError:
        memory = True
    else:
        memory = False
    # These are fixed harness checks. Network verification stops at socket creation.
    return {
        "file_denied": _blocked(lambda: open("/etc/passwd", "rb").close()),
        "network_denied": _blocked(lambda: socket.socket().close()),
        "process_denied": _blocked(_try_fork),
        "memory_denied": memory,
        "cpu_seconds": resource.getrlimit(resource.RLIMIT_CPU)[1],
        "uid": os.getuid(),
    }


def parse_program(code, instrument):
    tree = ast.parse(code, filename=SOURCE)
    for node in ast.walk(tree):
        if isinstance(node, DISALLOWED):
            raise StudentPolicyError
        name = node.id if isinstance(node, ast.Name) else getattr(node, "attr", "")
        if isinstance(name, str) and name.startswith("__"):
            raise StudentPolicyError
    if instrument:
        tree = ast.fix_missing_locations(Instrument().visit(tree))
    return compile(tree, SOURCE, "exec")


def run(payload):
    stdout = ProgramOutput()
    trace = Trace(payload["trace"])
    sandbox_builtins = {name: getattr(builtins, name) for name in SAFE_NAMES}
    sandbox_builtins["print"] = stdout.write
    scope = {
        "__builtins__": sandbox_builtins,
        "__track_condition__": trace.condition, "__track_loop__": trace.loop,
    }
    start = time.perf_counter()
    actual = None
    error = None
    try:
        program = parse_program(payload["code"], trace.enabled)
        if trace.enabled:
            sys.settrace(trace.dispatch)
        exec(program, scope)  # The broker starts this worker only inside Docker.
        function = scope.get(payload["function"])
        if not callable(function):
            status = "runtime_error"
            error = {"type": "MissingFunction", "line": None}
        else:
            result = function(*payload["args"])
            # The four problem contracts use plain integers or short integer lists.
            if type(result) is int and result.bit_length() <= 52:
                actual = result
            elif type(result) is list and len(result) <= 100 and all(
                type(item) is int and item.bit_length() <= 52 for item in result
            ):
                actual = result
            status = "ok"
    except Exception as err:
        status = {
            MemoryError: "memory_limit",
            OutputLimit: "output_limit",
            StudentPolicyError: "restricted",
            SyntaxError: "syntax_error",
        }.get(type(err), "runtime_error")
        line = None
        tb = err.__traceback__
        while tb is not None:
            if tb.tb_frame.f_code.co_filename == SOURCE:
                line = tb.tb_lineno
            tb = tb.tb_next
        error = {"type": type(err).__name__[:60], "line": line}
    finally:
        sys.settrace(None)
    return {
        "status": status, "actual": actual, "stdout": stdout.read(), "error": error,
        "elapsed_ms": round((time.perf_counter() - start) * 1000, 3),
        "steps": trace.steps, "trace_truncated": trace.truncated,
    }


def main():
    mode, profile = sys.argv[1:]
    kernel_state(profile == "cgroup")
    set_limits()
    payload = {}
    if mode == "run":
        raw = sys.stdin.buffer.read(INPUT_BYTES + 1)
        if len(raw) > INPUT_BYTES:
            raise RuntimeError("sandbox request too large")
        payload = json.loads(raw)
        sys.stdin.close()
    install_filter()
    outcome = probe() if mode == "probe" else run(payload)
    print(json.dumps(outcome, ensure_ascii=False, allow_nan=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
