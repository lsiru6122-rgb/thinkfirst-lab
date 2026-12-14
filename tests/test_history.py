import json
import sqlite3
from uuid import UUID

import pytest
from test_api import new_session, new_student

pytestmark = pytest.mark.anyio
WHEN = "2026-12-14T10:00:00+00:00"
SUMMARY = json.dumps({"status": "syntax_error", "ast_changed": None, "passed": 0, "total": 0})


async def test_history_pages_remain_stable_and_owned(client, tmp_path):
    owner = await new_student(client)
    other = await new_student(client)
    first = await new_session(client, owner)
    second = await new_session(client, owner, "nested-loops")
    other_session = await new_session(client, other)
    expected_runs = [f"{index:032x}" for index in range(108, 0, -1)]
    expected_lessons = []
    with sqlite3.connect(tmp_path / "tests.sqlite3") as db:
        for index in range(1, 109):
            session = (first, second)[index % 2]
            db.execute(
                "INSERT INTO attempts VALUES (?, ?, ?, 'run', 'fixture', 'fixture', 0, NULL, ?, ?)",
                (f"{index:032x}", session, str(UUID(int=index)), WHEN, SUMMARY),
            )
            request_id = str(UUID(int=(index + 1) // 2))
            db.execute(
                "INSERT INTO tutor_actions VALUES (?, ?, 'fixture', ?, ?)",
                (session, request_id, '{"kind":"hint","stage":"L1","source":"rules"}', WHEN),
            )
            expected_lessons.append((session, request_id))
        db.execute(
            "INSERT INTO attempts VALUES (?, ?, ?, 'run', 'fixture', 'fixture', 0, NULL, ?, ?)",
            (f"{1000:032x}", other_session, str(UUID(int=1000)), WHEN, SUMMARY),
        )
        db.execute(
            "INSERT INTO tutor_actions VALUES (?, ?, 'fixture', '{\"kind\":\"replay\"}', ?)",
            (first, str(UUID(int=1000)), WHEN),
        )

    default = await client.get("/api/history", headers=owner)
    assert default.status_code == 200 and default.headers["cache-control"] == "no-store"
    first_page = default.json()
    assert len(first_page["events"]) == len(first_page["learning_events"]) == 100
    assert [entry["run_id"] for entry in first_page["events"]] == expected_runs[:100]

    for param, next_field, records_field, key, expected in (
        ("before_run", "next_run_cursor", "events", lambda row: row["run_id"], expected_runs),
        ("before_learning", "next_learning_cursor", "learning_events",
         lambda row: (row["session_id"], row["request_id"]), sorted(expected_lessons, reverse=True)),
    ):
        request = {"limit": 17}
        collected = []
        for _ in range(7):
            response = await client.get("/api/history", headers=owner, params=request)
            assert response.status_code == 200
            page = response.json()
            collected.extend(key(row) for row in page[records_field])
            if page[next_field] is None:
                break
            request[param] = page[next_field]
        assert collected == expected and page[next_field] is None

        cursor = first_page[next_field]
        denied = await client.get("/api/history", headers=other, params={param: cursor})
        assert denied.status_code == 400 and denied.json()["code"] == "HISTORY_CURSOR_INVALID"
        different_session = next(session for session in (first, second) if session != first_page[records_field][-1]["session_id"])
        mismatch = await client.get(f"/api/sessions/{different_session}/history", headers=owner, params={param: cursor})
        assert mismatch.status_code == 400

    session_path = f"/api/sessions/{first}/history"
    assert (await client.get(session_path, headers=other)).status_code == 403
    page = (await client.get(session_path, headers=owner, params={"limit": 2})).json()
    assert len(page["events"]) == 2 and all(row["session_id"] == first for row in page["events"])
    assert page["next_run_cursor"] and page["next_learning_cursor"]
    for invalid in ({"limit": 101}, {"limit": 0}, {"before_run": "malformed"}, {"before_learning": "malformed"}):
        assert (await client.get("/api/history", headers=owner, params=invalid)).status_code == 400


async def test_new_history_entry_does_not_shift_older_page(client, tmp_path):
    owner = await new_student(client)
    session = await new_session(client, owner)
    with sqlite3.connect(tmp_path / "tests.sqlite3") as db:
        db.executemany(
            "INSERT INTO attempts VALUES (?, ?, ?, 'run', 'fixture', 'fixture', 0, NULL, ?, ?)",
            [(f"{index:032x}", session, str(UUID(int=index)), WHEN, SUMMARY) for index in (1, 2, 3)],
        )
    initial = (await client.get("/api/history?limit=2", headers=owner)).json()
    assert initial["next_run_cursor"] == f"{2:032x}"
    with sqlite3.connect(tmp_path / "tests.sqlite3") as db:
        db.execute(
            "INSERT INTO attempts VALUES (?, ?, ?, 'run', 'fixture', 'fixture', 0, NULL, ?, ?)",
            (f"{4:032x}", session, str(UUID(int=4)), "2026-12-14T10:01:00+00:00", SUMMARY),
        )
    older = (await client.get("/api/history", headers=owner, params={"limit": 2, "before_run": initial["next_run_cursor"]})).json()
    assert [row["run_id"] for row in older["events"]] == [f"{1:032x}"] and older["next_run_cursor"] is None
