from uuid import UUID

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.anyio


async def test_health_reports_web_process(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_catalog_returns_only_public_metadata(client: AsyncClient) -> None:
    response = await client.get("/api/problems")
    problems = response.json()

    assert response.status_code == 200
    assert [item["id"] for item in problems] == [
        "array-boundary",
        "binary-search",
        "nested-loops",
        "recursion",
    ]
    for item in problems:
        assert set(item) == {"id", "title", "description", "category", "difficulty"}


async def test_unavailable_execution_route_uses_error_contract(client: AsyncClient) -> None:
    response = await client.post("/api/sessions/phase-one/run", json={})
    body = response.json()

    assert response.status_code == 404
    assert set(body) == {"code", "message", "request_id"}
    assert body["code"] == "NOT_FOUND"
    assert body["request_id"] == response.headers["X-Request-ID"]
    UUID(body["request_id"])
