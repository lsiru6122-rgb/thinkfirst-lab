import json
import os
import secrets
import sqlite3
import threading
from http.server import ThreadingHTTPServer

import pytest
from httpx import AsyncClient
from runner.broker import Broker, create_handler
from runner.docker_engine import DockerSandbox
from test_api import new_session, new_student, run

from app.catalog import catalog
from app.config import PROJECT

pytestmark = [
    pytest.mark.docker,
    pytest.mark.skipif(os.environ.get("THINKFIRST_TEST_DOCKER") != "1", reason="real Docker opt-in"),
]


@pytest.fixture(scope="session")
def sandbox():
    profile = os.environ.get("THINKFIRST_TEST_RUNNER_PROFILE", "cgroup")
    engine = DockerSandbox(os.environ.get("THINKFIRST_SANDBOX_IMAGE", "thinkfirst-sandbox:phase2"), profile)
    report = engine.check()
    print(f"DOCKER QUALIFICATION {profile}: {json.dumps(report, sort_keys=True)}")
    yield engine
    leftover = engine.command("ps", "-a", "--filter", "label=org.thinkfirst.sandbox=true", "--format", "{{.ID}}")
    assert not leftover.strip(), "sandbox containers were left behind"


@pytest.fixture(scope="session")
def runner_connection(sandbox):
    token = secrets.token_urlsafe(40)
    server = ThreadingHTTPServer(("localhost", 0), create_handler(Broker(sandbox, token, 1)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield {"runner_url": f"http://localhost:{server.server_port}", "runner_token": token}
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.fixture
async def docker_client(open_client, runner_connection):
    async with open_client(**runner_connection) as client:
        yield client


@pytest.mark.anyio
@pytest.mark.parametrize("problem_id", list(catalog))
async def test_four_starters_fail_and_reference_solutions_submit(docker_client: AsyncClient, problem_id, tmp_path):
    client = docker_client
    headers = await new_student(client)
    session = await new_session(client, headers, problem_id)
    problem = catalog[problem_id]
    starter = await run(client, headers, session, problem.starter_code)
    assert starter.status_code == 200, starter.text
    initial = starter.json()
    assert initial["passed"] < initial["total"]
    assert initial["total"] == len(problem.public_cases)
    assert initial["diagnostics"]
    assert initial["ast_changed"] is False
    assert "counterexample" not in initial
    with sqlite3.connect(tmp_path / "tests.sqlite3") as database:
        stored = database.execute("SELECT evidence FROM attempt_learning WHERE claim_id=?", (initial["run_id"],)).fetchone()
    probe = json.loads(stored[0])["counterexample"]
    hidden = json.loads((PROJECT / "problems" / "private" / "cases.json").read_text())[problem_id]
    assert probe["args"] not in [case["args"] for case in hidden] + [case.args for case in problem.public_cases]
    assert probe["actual"] != probe["expected"]
    trace = initial["trace"]
    assert trace["steps"] and all(step["line"] > 0 for step in trace["steps"])
    if problem_id == "binary-search":
        assert initial["public_results"][0]["actual"] == -1
        assert initial["public_results"][0]["case"]["expected"] == 0
        assert next(item for item in initial["public_results"] if item["case_id"] == "empty")["status"] == "passed"
        assert any(step["condition"] is False for step in trace["steps"])
    elif problem_id == "nested-loops":
        assert any(step["event"] == "loop" and "count" in step["variables"] for step in trace["steps"])
    elif problem_id == "recursion":
        assert trace["truncated"]
        assert any(step["event"] == "call" and step["depth"] >= 2 for step in trace["steps"])

    code = (PROJECT / "problems" / "private" / "solutions" / f"{problem_id}.py").read_text()
    submitted = await run(client, headers, session, code, "submit")
    assert submitted.status_code == 200, submitted.text
    result = submitted.json()
    assert result["passed"] == result["total"] == len(problem.public_cases) + 5
    assert result["completed"] and result["ast_changed"]
    assert result["score"] == 100 and result["score_factors"]["effective"] == 1
    assert [item["case_id"] for item in result["public_results"]] == [case.id for case in problem.public_cases]
    assert {"cases", "reference_code", "hidden_results", "hidden_cases"}.isdisjoint(result)
    assert (await run(client, headers, session, code, "submit")).status_code == 409
    history = (await client.get("/api/history", headers=headers)).json()
    assert problem_id in history["completed_problems"]
    assert len(history["events"]) == 2
    print(f"{problem_id}: starter {initial['passed']}/{initial['total']}, reference {result['passed']}/{result['total']}")


@pytest.mark.anyio
async def test_valid_half_open_lt_is_not_a_closed_interval_failure(docker_client):
    headers = await new_student(docker_client)
    session = await new_session(docker_client, headers)
    result = await run(docker_client, headers, session, """def binary_search(arr, target):
    left, right = 0, len(arr)
    while left < right:
        mid = (left + right) // 2
        if arr[mid] == target:
            return mid
        if arr[mid] < target:
            left = mid + 1
        else:
            right = mid
    return -1
""")
    assert result.status_code == 200
    assert result.json()["status"] == "passed"
    assert all(item["rule_id"] != "binary.closed-interval" for item in result.json()["diagnostics"])


@pytest.mark.parametrize(("code", "status"), [
    ("def exercise():\n    while True: pass\n", "timeout"),
    ("def exercise():\n    return [0] * 22000000\n", "memory_limit"),
    ("def exercise():\n    print('x' * 40000)\n", "output_limit"),
    ("def exercise():\n    return open('/etc/passwd')\n", "runtime_error"),
    ("def exercise():\n    import socket\n", "restricted"),
])
def test_resource_and_access_limits_execute_inside_docker(sandbox, code, status):
    response = sandbox.execute(code, "exercise", [], True)
    assert response["status"] == status
    assert len(response["stdout"].encode()) <= 16 * 1024
    print(f"DOCKER NEGATIVE {status}, stdout bytes={len(response['stdout'].encode())}")
