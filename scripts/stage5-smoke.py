"""Exercise a disposable Compose installation and measure its regular HTTP APIs."""

import argparse
import json
import math
import os
import platform
import statistics
from collections import Counter
from pathlib import Path
from time import perf_counter
from urllib.request import Request, urlopen
from uuid import uuid4


def request(url, path, token=None, data=None):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    with urlopen(Request(url + path, data=data, headers=headers), timeout=80) as response:
        return response.status, response.read()


def call(url, path, token=None, *, post=False, **body):
    status, payload = request(url, path, token, body if post or body else None)
    assert 200 <= status < 300, (path, status)
    return json.loads(payload)


def smoke(url, source):
    assert call(url, "/health")["status"] == "ok"
    page_status, page = request(url, "/")
    assert page_status == 200 and b'<div id="root">' in page
    problems = call(url, "/api/problems")
    assert {problem["id"] for problem in problems} == {"array-boundary", "binary-search", "nested-loops", "recursion"}
    students = []
    results = []
    for problem in problems:
        problem_id = problem["id"]
        detail = call(url, f"/api/problems/{problem_id}")
        student = call(url, "/api/auth/anonymous", post=True)["token"]
        session = call(url, "/api/sessions", student, problem_id=problem_id, request_id=str(uuid4()))["session_id"]
        route = f"/api/sessions/{session}"
        run = call(url, route + "/run", student, code=detail["starter_code"], request_id=str(uuid4()))
        public_cases = len(detail["public_cases"])
        assert public_cases >= 3 and run["passed"] < run["total"] == public_cases, (problem_id, run["passed"], run["total"])
        hint = call(url, route + "/hint", student, run_id=run["run_id"], request_id=str(uuid4()))
        assert hint["stage"] == "L1" and hint["source"] == "rules" and "answer" not in hint["hint"]
        solution = (source / "problems/private/solutions" / f"{problem_id}.py").read_text(encoding="utf-8")
        submitted = call(url, route + "/submit", student, code=solution, request_id=str(uuid4()))
        assert submitted["passed"] == submitted["total"] >= public_cases + 5 and submitted["completed"], (
            problem_id, submitted["passed"], submitted["total"],
        )
        history = call(url, route + "/history", student)
        assert [event["mode"] for event in history["events"]] == ["submit", "run"]
        assert history["events"][0]["run_id"] == submitted["run_id"] and history["score_factors"] is not None
        assert history["learning_events"][0]["kind"] == "hint"
        students.append({"token": student, "session": session, "history": history})
        results.append({
            "problem": problem_id,
            "public_passed": run["passed"],
            "public_total": run["total"],
            "submitted_passed": submitted["passed"],
            "submitted_total": submitted["total"],
            "hint_source": hint["source"],
        })
    teacher = call(url, "/api/auth/teacher", key=os.environ["THINKFIRST_TEACHER_KEY"])["token"]
    summary = call(url, "/api/teacher/summary?class_id=local", teacher)
    assert summary["counts"] == {"learners": len(students), "sessions": len(students)}
    assert summary["outcomes"]["completed"] == len(students)
    return students, teacher, results


def measure(url, path, token=None, samples=30, warmup=5):
    for _ in range(warmup):
        status, _ = request(url, path, token)
        assert status == 200
    durations = []
    statuses = Counter()
    for _ in range(samples):
        started = perf_counter()
        status, _ = request(url, path, token)
        durations.append((perf_counter() - started) * 1000)
        statuses[status] += 1
    return {
        "endpoint": path, "samples": samples, "warmup": warmup, "http_statuses": dict(statuses),
        "p50_ms": round(statistics.median(durations), 3),
        "p95_ms": round(sorted(durations)[math.ceil(samples * 0.95) - 1], 3),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("source", type=Path)
    parser.add_argument("state", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--after-restart", action="store_true")
    args = parser.parse_args()
    if args.after_restart:
        students = json.loads(args.state.read_text())
        for index, student in enumerate(students):
            history = call(args.url, f"/api/sessions/{student['session']}/history", student["token"])
            assert history == student["history"], f"History changed after restart for test account {index + 1}"
        report = json.loads(args.report.read_text())
        report["histories_retained_after_restart"] = len(students)
    else:
        students, teacher, results = smoke(args.url, args.source)
        args.state.write_text(json.dumps(students))
        timings = [
            measure(args.url, "/api/problems"),
            measure(args.url, "/api/history?limit=30", students[0]["token"]),
            measure(args.url, "/api/teacher/summary?class_id=local", teacher),
        ]
        assert all(result["http_statuses"] == {200: result["samples"]} for result in timings)
        report = {
            "system": platform.platform(), "cpu_count": os.cpu_count(),
            "cohort": "four isolated automation accounts and four real sandbox runs and submissions",
            "problems": results, "http": timings,
        }
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
