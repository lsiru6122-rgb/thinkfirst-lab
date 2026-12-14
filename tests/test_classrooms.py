import csv
import io
import json
import secrets
import sqlite3
from uuid import uuid4

import pytest
from test_api import new_session, new_student, run

pytestmark = pytest.mark.anyio


async def teacher(client, key):
    response = await client.post("/api/auth/teacher", json={"key": key})
    assert response.status_code == 201
    return {"Authorization": "Bearer " + response.json()["token"]}


async def change(client, headers, path, request_id=None, **fields):
    return await client.post(path, headers=headers, json={"request_id": request_id or str(uuid4()), **fields})


async def test_reporting_empty_and_permissions(open_client):
    key = secrets.token_urlsafe(32)
    async with open_client(teacher_key=key) as client:
        account = await teacher(client, key)
        student = await new_student(client)
        for route in ("summary", "export"):
            path = f"/api/teacher/{route}?class_id=local"
            assert (await client.get(path)).status_code == 401
            assert (await client.get(path, headers=student)).status_code == 403
            assert (await client.get(path.replace("local", "other"), headers=account)).status_code == 403
        response = await client.get("/api/teacher/summary?class_id=local", headers=account)
        assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
        assert response.json()["status"] == "empty"
        assert response.json()["counts"] == {"learners": 0, "sessions": 0}
        assert response.json()["outcomes"] is None
        malformed = await client.get("/api/teacher/summary?class_id=local&date_from=2026-12-12&date_to=2026-12-10", headers=account)
        assert malformed.status_code == 400
        unknown = await client.get("/api/teacher/summary?class_id=local&problem_id=missing", headers=account)
        assert unknown.status_code == 400


async def test_join_rotate_replay_and_legacy_placement(open_client, tmp_path):
    key = secrets.token_urlsafe(32)
    async with open_client(teacher_key=key) as client:
        account = await teacher(client, key)
        student = await new_student(client)
        old = await new_session(client, student)
        assert (await run(client, student, old, "def legacy(")).status_code == 200
        with sqlite3.connect(tmp_path / "tests.sqlite3") as db:
            # Pre-Stage 4 databases have sessions without a placement row.
            db.execute("DELETE FROM session_classes WHERE session_id=?", (old,))
        path = "/api/teacher/classes"
        req = str(uuid4())
        added = await change(client, account, path, request_id=req, name="實驗班")
        assert added.status_code == 201, added.text
        class_id, code = added.json()["id"], added.json()["invite_code"]
        replay = await change(client, account, path, request_id=req, name="實驗班")
        assert replay.json() == {"id": class_id, "name": "實驗班"}
        assert (await change(client, account, path, request_id=req, name="另一班")).status_code == 409
        assert (await change(client, student, path, name="無權建立")).status_code == 403
        summary = await client.get(path, headers=account)
        assert code not in summary.text
        assert len(summary.json()["classes"]) == 2
        assert (await change(client, student, "/api/classes/join", invite_code=code)).json()["id"] == class_id
        new = await new_session(client, student)
        minted = await change(client, account, f"{path}/{class_id}/invite")
        assert minted.status_code == 200 and minted.json()["invite_code"] != code
        assert (await change(client, student, "/api/classes/join", invite_code=code)).status_code == 400
        assert (await change(client, account, f"{path}/{class_id}/rename", name="演算法實作")).status_code == 200
        assert (await client.get("/api/classes/current", headers=student)).json()["name"] == "演算法實作"
        assert (await change(client, student, "/api/classes/join", invite_code=None)).json()["id"] == "local"
        assert len((await client.get("/api/history", headers=student)).json()["events"]) == 1
        with sqlite3.connect(tmp_path / "tests.sqlite3") as db:
            assert db.execute("SELECT class_id FROM session_classes WHERE session_id=?", (new,)).fetchone() == (class_id,)
            assert code not in "".join(db.iterdump()) and minted.json()["invite_code"] not in "".join(db.iterdump())
        for id_ in ("local", class_id):
            report = await client.get(f"/api/teacher/summary?class_id={id_}", headers=account)
            assert report.json()["counts"] == {"learners": 1, "sessions": 1}
            assert report.json()["status"] == "small_sample" and report.json()["outcomes"] is None
            export = await client.get(f"/api/teacher/export?class_id={id_}", headers=account)
            assert "樣本不足" in export.text and "完成率" not in export.text

    async with open_client(teacher_key=key, class_id="other-scope") as client:
        other_teacher = await teacher(client, key)
        assert (await client.get(f"/api/teacher/export?class_id={class_id}", headers=other_teacher)).status_code == 403
        assert (await change(client, other_teacher, f"/api/teacher/classes/{class_id}/invite")).status_code == 403
        other_student = await new_student(client)
        assert (await change(client, other_student, "/api/classes/join", invite_code=minted.json()["invite_code"])).status_code == 400


async def test_report_first_error_utc8_filters_and_csv(open_client, tmp_path):
    key = secrets.token_urlsafe(32)
    async with open_client(teacher_key=key) as client:
        account = await teacher(client, key)
        classroom = (await change(client, account, "/api/teacher/classes", name="=SUM(4,4)")).json()
        sessions = []
        for _ in range(4):
            student = await new_student(client)
            await change(client, student, "/api/classes/join", invite_code=classroom["invite_code"])
            sessions.append(await new_session(client, student))
        with sqlite3.connect(tmp_path / "tests.sqlite3") as db:
            for i, session in enumerate(sessions):
                start = "2026-12-11T16:00:00+00:00" if i < 3 else "2026-12-11T15:59:59+00:00"
                db.execute("UPDATE sessions SET started_at=?, completed_at=? WHERE id=?", (start, start if i < 2 else None, session))
                for step, status in enumerate(("failed", "syntax_error")):
                    claim = str(uuid4())
                    db.execute("INSERT INTO attempts VALUES (?, ?, ?, 'run', 'fixture', 'fixture', 0, NULL, ?, ?)", (
                        claim, session, str(uuid4()), f"2026-12-12T01:0{step}:00+00:00", json.dumps({"status": status}),
                    ))
                    db.execute("INSERT INTO attempt_learning VALUES (?, NULL, '{}', '{}', ?, ?)", (claim, step, int(i == 0 and step == 1)))
                if i in (1, 2):
                    db.execute(
                        "INSERT INTO tutor_hints(session_id,stage,prediction_id,payload,answer,first_correct,attempts)"
                        " VALUES (?, ?, ?, '{}', '0', ?, 1)", (session, 3 - i, str(uuid4()), int(i == 2)),
                    )
                if i < 2:
                    db.execute("INSERT INTO scores VALUES (?, ?)", (session, json.dumps({"score": 100 if i == 0 else 47})))
        params = {"class_id": classroom["id"], "date_from": "2026-12-12", "date_to": "2026-12-12", "problem_id": "binary-search"}
        response = await client.get("/api/teacher/summary", headers=account, params=params)
        assert response.status_code == 200, response.text
        report = response.json()
        assert report["status"] == "ready" and report["counts"] == {"learners": 3, "sessions": 3}
        result = report["outcomes"]
        assert result["completion_rate"] == 2 / 3 and result["unassisted_rate"] == 1 / 2
        assert result["effective_changes"] == 1 and result["scores"] == {"sessions": 2, "mean": None}
        assert result["predictions"] == {"answered": 2, "correct": None, "rate": None}
        assert [item["sessions"] for item in result["hints"]] == [1, 1, 1, 0]
        assert result["error_denominator"] == 3 and [item["id"] for item in result["errors"]] == ["failed"]
        assert result["errors"][0]["problems"][0]["sessions"] == 3
        csv_result = await client.get("/api/teacher/export", headers=account, params=params)
        assert csv_result.status_code == 200 and csv_result.headers["cache-control"] == "no-store"
        assert csv_result.content.startswith(b"\xef\xbb\xbf")
        rows = list(csv.reader(io.StringIO(csv_result.content.decode("utf-8-sig"))))
        assert ["篩選", "班級", "'=SUM(4,4)"] in rows
        assert ["成效", "完成率", str(result["completion_rate"]), "3"] in rows
        assert ["成效", "無提示修復率", "0.5", "2"] in rows
        for id_ in sessions:
            assert id_ not in response.text and id_ not in csv_result.text
        assert classroom["invite_code"] not in response.text and classroom["invite_code"] not in csv_result.text


@pytest.mark.parametrize(("answers", "expected"), [
    ([(None,), (), (), ()], {"answered": 0, "correct": None, "rate": None}),
    ([(1, 0), (1,), (0,), (None,)], {"answered": 4, "correct": None, "rate": None}),
    ([(0,), (), (0,), (0,)], {"answered": 3, "correct": 0, "rate": 0.0}),
    ([(1, 0), (1,), (1,), (0,)], {"answered": 5, "correct": 3, "rate": 0.6}),
])
async def test_prediction_privacy_counts_distinct_answering_students(open_client, tmp_path, answers, expected):
    key = secrets.token_urlsafe(32)
    async with open_client(teacher_key=key) as client:
        account = await teacher(client, key)
        first, second, third = [await new_student(client) for _ in range(3)]
        sessions = [await new_session(client, student) for student in (first, first, second, third)]
        with sqlite3.connect(tmp_path / "tests.sqlite3") as db:
            for session, first_answers in zip(sessions, answers, strict=True):
                db.executemany(
                    "INSERT INTO tutor_hints(session_id,stage,prediction_id,payload,answer,first_correct,attempts)"
                    " VALUES (?, ?, ?, '{}', '0', ?, ?)",
                    [(session, stage, str(uuid4()), correct, int(correct is not None))
                     for stage, correct in enumerate(first_answers, start=1)],
                )

        report = await client.get("/api/teacher/summary?class_id=local", headers=account)
        assert report.status_code == 200
        assert report.json()["status"] == "ready"
        assert report.json()["counts"] == {"learners": 3, "sessions": 4}
        assert report.json()["outcomes"]["predictions"] == expected

        export = await client.get("/api/teacher/export?class_id=local", headers=account)
        assert export.status_code == 200
        rows = list(csv.reader(io.StringIO(export.content.decode("utf-8-sig"))))
        rate = "" if expected["rate"] is None else str(expected["rate"])
        assert ["成效", "首答預測正確率", rate, str(expected["answered"])] in rows
