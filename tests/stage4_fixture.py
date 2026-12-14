"""Run the archived Stage 4 application in a fresh interpreter against a test database."""

import asyncio
import json
import sys
from pathlib import Path
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.main import create_app


async def main():
    state = json.load(sys.stdin)
    key = uuid4().hex
    app = create_app(Settings(database=Path(sys.argv[1]), teacher_key=key))
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            if not state:
                student = await client.post("/api/auth/anonymous")
                teacher = await client.post("/api/auth/teacher", json={"key": key})
                assert student.status_code == teacher.status_code == 201
                state["student"] = {"Authorization": "Bearer " + student.json()["token"]}
                created = await client.post(
                    "/api/teacher/classes", json={"request_id": str(uuid4()), "name": "Stage 4 migration fixture"},
                    headers={"Authorization": "Bearer " + teacher.json()["token"]},
                )
                assert created.status_code == 201
                classroom = created.json()
                joined = await client.post("/api/classes/join", headers=state["student"], json={
                    "invite_code": classroom["invite_code"], "request_id": str(uuid4()),
                })
                assert joined.status_code == 200
                session = await client.post("/api/sessions", headers=state["student"], json={
                    "problem_id": "binary-search", "request_id": str(uuid4()),
                })
                assert session.status_code == 201
                state["session"] = session.json()["session_id"]
                run = await client.post(
                    f"/api/sessions/{state['session']}/run", headers=state["student"],
                    json={"code": "def incomplete(", "request_id": str(uuid4())},
                )
                assert run.status_code == 200 and run.json()["status"] == "syntax_error"
            history = await client.get("/api/history", headers=state["student"])
            current = await client.get("/api/classes/current", headers=state["student"])
            assert history.status_code == current.status_code == 200
            state["events"] = history.json()["events"]
            state["classroom"] = current.json()
    print(json.dumps(state))


if __name__ == "__main__":
    asyncio.run(main())
