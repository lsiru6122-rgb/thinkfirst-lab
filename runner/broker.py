"""Private HTTP bridge. The web API never receives the Docker socket."""

import argparse
import hmac
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore

from .counterexamples import boundary_probes
from .docker_engine import (
    CASE_WALL_SECONDS,
    CaseTimeout,
    DockerSandbox,
    FrameTooLarge,
    SandboxUnavailable,
)

ROOT = Path(__file__).resolve().parent.parent / "problems"
MAX_REQUEST = 40 * 1024
MAX_JOB_SECONDS = 48


class Broker:
    def __init__(self, sandbox: DockerSandbox, secret: str, concurrency: int):
        self.sandbox = sandbox
        self.secret = secret
        self.slots = BoundedSemaphore(concurrency)
        self.catalog = {item["id"]: item for item in json.loads((ROOT / "catalog.json").read_bytes())}
        self.hidden = json.loads((ROOT / "private" / "cases.json").read_bytes())
        if self.catalog.keys() != self.hidden.keys():
            raise ValueError("public and private problem IDs differ")

    def evaluate(self, problem: dict, code: str, mode: str, traced: str) -> dict:
        deadline = time.monotonic() + MAX_JOB_SECONDS
        outcomes = []
        trace = {"case_id": traced, "steps": [], "truncated": False}
        for case in problem["public_cases"]:
            if time.monotonic() >= deadline:
                raise SandboxUnavailable("job deadline reached")
            result = self.sandbox.execute(code, problem["function_name"], case["args"], case["id"] == traced)
            if case["id"] == traced:
                trace = {
                    "case_id": traced, "steps": result["steps"], "truncated": result["trace_truncated"],
                }
            status = self.verdict(result, case["expected"])
            outcomes.append({
                "case_id": case["id"], "status": status, "actual": result["actual"],
                "stdout": result["stdout"], "error": result["error"], "elapsed_ms": result["elapsed_ms"],
            })
        hidden_passed = 0
        hidden_total = 0
        counterexample = None
        if mode == "submit":
            hidden = self.hidden[problem["id"]]
            hidden_total = len(hidden)
            for case in hidden:
                if time.monotonic() >= deadline:
                    raise SandboxUnavailable("job deadline reached")
                result = self.sandbox.execute(code, problem["function_name"], case["args"], False)
                hidden_passed += self.verdict(result, case["expected"]) == "passed"
        else:
            counterexample = self.counterexample(problem, code, outcomes, deadline)
        return {
            "public_results": outcomes, "trace": trace,
            "passed": hidden_passed + sum(case["status"] == "passed" for case in outcomes),
            "total": hidden_total + len(outcomes),
            "counterexample": counterexample,
        }

    def counterexample(self, problem, code, outcomes, deadline):
        eligible = {"failed", "runtime_error"} if problem["id"] == "recursion" else {"failed"}
        case = next((case for case, result in zip(problem["public_cases"], outcomes) if result["status"] in eligible), None)
        if case is None:
            return None
        excluded = [item["args"] for item in problem["public_cases"] + self.hidden[problem["id"]]]
        for index, (args, expected) in enumerate(boundary_probes(problem, case, code, excluded)):
            if index == 2 or time.monotonic() + CASE_WALL_SECONDS + 1 >= deadline:
                break
            try:
                result = self.sandbox.execute(code, problem["function_name"], args, False)
            except SandboxUnavailable:
                # The public run is already complete. Only demonstrated violations qualify as probes.
                return None
            status = self.verdict(result, expected)
            if status in eligible:
                return {"args": args, "expected": expected, "status": status, "actual": result["actual"]}
        return None

    @staticmethod
    def verdict(result: dict, expected: int | list) -> str:
        if result["status"] != "ok":
            return result["status"]
        actual = result["actual"]
        return "passed" if type(actual) is type(expected) and actual == expected else "failed"


def create_handler(broker: Broker):
    class Handler(BaseHTTPRequestHandler):
        server_version = "ThinkFirstRunner"
        sys_version = ""

        def setup(self):
            super().setup()
            self.connection.settimeout(8)

        def deliver(self, status, value):
            raw = json.dumps(value, ensure_ascii=False, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(raw)

        def authenticate(self):
            incoming = self.headers.get("Authorization", "")
            if hmac.compare_digest(incoming.encode(), f"Bearer {broker.secret}".encode()):
                return True
            self.deliver(401, {"code": "RUNNER_UNAUTHORIZED"})
            return False

        def do_GET(self):
            if not self.authenticate():
                return
            if self.path != "/health":
                self.deliver(404, {"code": "RUNNER_NOT_FOUND"})
                return
            ready = broker.sandbox.available
            self.deliver(200 if ready else 503, {"ready": ready, "profile": broker.sandbox.profile})

        def do_POST(self):
            if not self.authenticate():
                return
            if self.path != "/evaluate":
                self.deliver(404, {"code": "RUNNER_NOT_FOUND"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_REQUEST or self.headers.get("Transfer-Encoding"):
                    raise ValueError
                request = json.loads(self.rfile.read(length))
                if set(request) != {"problem_id", "code", "mode", "trace_case_id"}:
                    raise ValueError
                problem = broker.catalog[request["problem_id"]]
                code = request["code"]
                mode = request["mode"]
                traced = request["trace_case_id"]
                if not isinstance(code, str) or not 0 < len(code.encode()) <= 16 * 1024:
                    raise ValueError
                if mode not in {"run", "submit"} or traced not in {c["id"] for c in problem["public_cases"]}:
                    raise ValueError
            except (KeyError, TypeError, ValueError, TimeoutError):
                self.deliver(400, {"code": "RUNNER_INVALID_INPUT"})
                return
            if not broker.sandbox.available:
                self.deliver(503, {"code": "RUNNER_UNAVAILABLE"})
                return
            if not broker.slots.acquire(blocking=False):
                self.deliver(429, {"code": "RUNNER_BUSY"})
                return
            try:
                result = broker.evaluate(problem, code, mode, traced)
            except (SandboxUnavailable, OSError, KeyError, TypeError, ValueError):
                self.deliver(503, {"code": "RUNNER_UNAVAILABLE"})
                return
            finally:
                broker.slots.release()
            self.deliver(200, result)

    return Handler


def main():
    cli = argparse.ArgumentParser(description="ThinkFirst Lab private Docker runner")
    cli.add_argument("--check", action="store_true", help="verify the sandbox image and kernel policy")
    args = cli.parse_args()
    profile = os.environ.get("THINKFIRST_RUNNER_PROFILE", "cgroup")
    image = os.environ.get("THINKFIRST_SANDBOX_IMAGE", "thinkfirst-sandbox:phase2")
    try:
        sandbox = DockerSandbox(image, profile)
        probes = sandbox.check()
    except (SandboxUnavailable, CaseTimeout, FrameTooLarge) as error:
        raise SystemExit(f"Sandbox qualification failed ({profile}): {error}") from None
    print(json.dumps({"profile": profile, "isolation": probes}), flush=True)
    if args.check:
        return
    secret = os.environ.get("THINKFIRST_RUNNER_TOKEN", "")
    if len(secret) < 32:
        raise SystemExit("THINKFIRST_RUNNER_TOKEN must be configured with at least 32 characters")
    concurrency = int(os.environ.get("THINKFIRST_RUNNER_CONCURRENCY", "1"))
    if not 1 <= concurrency <= 4 or profile == "process" and concurrency != 1:
        raise SystemExit("The process profile supports one concurrent execution")
    host = os.environ.get("THINKFIRST_RUNNER_HOST", "localhost")
    port = int(os.environ.get("THINKFIRST_RUNNER_PORT", "8020"))
    server = ThreadingHTTPServer((host, port), create_handler(Broker(sandbox, secret, concurrency)))
    server.serve_forever()


if __name__ == "__main__":
    main()
