import secrets
import time
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient

from app.catalog import catalog

pytestmark = pytest.mark.anyio


async def new_student(client: AsyncClient) -> dict[str, str]:
    result = await client.post("/api/auth/anonymous")
    assert result.status_code == 201
    return {"Authorization": "Bearer " + result.json()["token"]}


async def new_session(client, headers, problem_id="binary-search", request_id=None):
    response = await client.post(
        "/api/sessions", headers=headers,
        json={"problem_id": problem_id, "request_id": request_id or str(uuid4())},
    )
    assert response.status_code == 201, response.text
    return response.json()["session_id"]


async def run(client, headers, session, code, mode="run", request_id=None, case_id=None):
    return await client.post(
        f"/api/sessions/{session}/{mode}", headers=headers,
        json={"code": code, "request_id": request_id or str(uuid4()), "trace_case_id": case_id},
    )


async def test_health_reports_web_process(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_catalog_and_detail_expose_only_public_fields(client):
    response = await client.get("/api/problems")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == list(catalog)
    for item in response.json():
        assert set(item) == {"id", "title", "description", "category", "difficulty"}
        detail = await client.get("/api/problems/" + item["id"])
        assert detail.status_code == 200
        assert len(detail.json()["public_cases"]) >= 3
        assert {"reference_code", "hidden_cases", "prediction_answer"}.isdisjoint(detail.json())
        assert all(set(case) == {"id", "label", "args", "expected"} for case in detail.json()["public_cases"])


async def test_unconfigured_runner_fails_closed_and_saves_no_fake_run(client):
    headers = await new_student(client)
    session = await new_session(client, headers)
    response = await run(client, headers, session, catalog["binary-search"].starter_code)
    assert response.status_code == 503
    assert response.json()["code"] == "RUNNER_UNAVAILABLE"
    assert response.json()["request_id"] == response.headers["X-Request-ID"]
    UUID(response.json()["request_id"])
    history = await client.get(f"/api/sessions/{session}/history", headers=headers)
    assert history.json()["events"] == []


async def test_syntax_line_and_idempotent_operation(client):
    headers = await new_student(client)
    request_id = str(uuid4())
    session = await new_session(client, headers, request_id=request_id)
    assert session == await new_session(client, headers, request_id=request_id)
    broken = "def binary_search(arr, target)\n    return -1\n"
    key = str(uuid4())
    response = await run(client, headers, session, broken, request_id=key)
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "syntax_error"
    assert result["syntax_error"]["line"] == 1
    assert result["syntax_error"]["column"] == 31
    assert result["public_results"] == []
    assert (await run(client, headers, session, broken, request_id=key)).json() == result
    changed = await run(client, headers, session, broken + "# changed", request_id=key)
    assert changed.status_code == 409
    history = await client.get("/api/history", headers=headers)
    assert len(history.json()["events"]) == 1
    assert {"code", "stdout", "trace"}.isdisjoint(history.json()["events"][0])


async def test_student_ownership_and_tutor_run_requirement_are_enforced(client):
    owner = await new_student(client)
    other = await new_student(client)
    session = await new_session(client, owner)
    path = f"/api/sessions/{session}"
    assert (await client.get(path + "/history")).status_code == 401
    assert (await client.get(path + "/history", headers=other)).status_code == 403
    assert (await run(client, other, session, "pass")).status_code == 403
    hint = {"run_id": "unavailable", "request_id": str(uuid4())}
    assert (await client.post(path + "/hint", headers=other, json=hint)).status_code == 403
    assert (await client.post(path + "/hint", headers=owner, json=hint)).status_code == 409
    assert (await client.get(path + "/tutor", headers=other)).status_code == 403
    assert (await client.get("/api/teacher/summary?class_id=local", headers=owner)).status_code == 403


async def test_learning_history_survives_reopening_database_and_old_token_expiry(open_client, monkeypatch):
    key = secrets.token_urlsafe(32)
    async with open_client(teacher_key=key) as first:
        owner = await new_student(first)
        session = await new_session(first, owner)
        for mode in ("run", "submit"):
            response = await run(first, owner, session, "def binary_search(arr, target)\n    return -1\n", mode)
            assert response.status_code == 200
            assert response.json()["status"] == "syntax_error"
        original_history = (await first.get("/api/history", headers=owner)).json()
        assert [event["mode"] for event in original_history["events"]] == ["submit", "run"]
        teacher = await first.post("/api/auth/teacher", json={"key": key})
        assert teacher.status_code == 201
        teacher_headers = {"Authorization": "Bearer " + teacher.json()["token"]}

    later = time.time() + 2 * 24 * 60 * 60
    monkeypatch.setattr("app.services.store.time", SimpleNamespace(time=lambda: later))
    async with open_client(teacher_key=key) as restarted:
        other = await new_student(restarted)
        reloaded = await restarted.get("/api/history", headers=owner)
        assert reloaded.status_code == 200
        assert reloaded.json() == original_history
        assert (await restarted.get("/api/history", headers=other)).json()["events"] == []
        assert (await restarted.get(f"/api/sessions/{session}/history", headers=other)).status_code == 403
        assert (await restarted.get("/api/teacher/summary?class_id=local", headers=teacher_headers)).status_code == 401


async def test_teacher_token_is_scoped_to_configured_role_and_class(open_client):
    key = secrets.token_urlsafe(32)
    async with open_client(teacher_key=key, class_id="lab-a") as client:
        assert (await client.post("/api/auth/teacher", json={"key": "wrong"})).status_code == 403
        teacher = await client.post("/api/auth/teacher", json={"key": key})
        assert teacher.status_code == 201
        headers = {"Authorization": "Bearer " + teacher.json()["token"]}
        assert (await client.get("/api/teacher/summary?class_id=lab-b", headers=headers)).status_code == 403
        summary = await client.get("/api/teacher/summary?class_id=lab-a", headers=headers)
        assert summary.status_code == 200 and summary.json()["status"] == "empty"
        assert (await client.get("/api/history", headers=headers)).status_code == 403


async def test_rate_limits_and_request_sizes(open_client):
    async with open_client(requests_per_minute=1) as client:
        headers = await new_student(client)
        session = await new_session(client, headers)
        assert (await run(client, headers, session, "if")).status_code == 200
        limited = await run(client, headers, session, "if")
        assert limited.status_code == 429
        assert limited.headers["Retry-After"]
        too_large = await run(client, headers, session, "字" * 15000)
        assert too_large.status_code == 413


async def test_cross_origin_allowlist_uses_exact_origins(open_client):
    async with open_client(allowed_origins=("https://lab.example",)) as client:
        common = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization"}
        allowed = await client.options("/api/sessions", headers={**common, "Origin": "https://lab.example"})
        assert allowed.headers["Access-Control-Allow-Origin"] == "https://lab.example"
        rejected = await client.options("/api/sessions", headers={**common, "Origin": "https://elsewhere.example"})
        assert "Access-Control-Allow-Origin" not in rejected.headers
