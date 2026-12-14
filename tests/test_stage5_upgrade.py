import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from test_api import new_session, run

BASELINE = os.environ.get("THINKFIRST_TEST_STAGE4_SOURCE")
pytestmark = [
    pytest.mark.anyio,
    pytest.mark.skipif(not BASELINE, reason="requires the archived Stage 4 source"),
]


def stage4_snapshot(database, state):
    source = Path(BASELINE).resolve(strict=True)
    script = Path(__file__).with_name("stage4_fixture.py")
    output = subprocess.run(
        [sys.executable, "-B", str(script), str(database)], cwd=source,
        env={**os.environ, "PYTHONPATH": str(source / "backend"), "THINKFIRST_TUTOR_AI_ENABLED": "0"},
        input=json.dumps(state), text=True, capture_output=True, timeout=30, check=True,
    )
    return json.loads(output.stdout)


async def test_stage4_upgrade_rollback_and_reupgrade_use_same_anonymous_records(open_client, tmp_path):
    database = tmp_path / "tests.sqlite3"
    original = stage4_snapshot(database, {})
    student = original["student"]

    async with open_client() as upgraded:
        page = (await upgraded.get("/api/history?limit=1", headers=student)).json()
        assert page["events"] == original["events"] and page["next_run_cursor"] is None
        assert (await upgraded.get("/api/classes/current", headers=student)).json() == original["classroom"]
        extra = await new_session(upgraded, student, "array-boundary")
        result = await run(upgraded, student, extra, "def incomplete(")
        assert result.status_code == 200 and result.json()["status"] == "syntax_error"
        updated = (await upgraded.get("/api/history", headers=student)).json()["events"]
        assert {event["session_id"] for event in updated} == {extra, original["session"]}

    rolled_back = stage4_snapshot(database, original)
    assert rolled_back["events"] == updated
    assert rolled_back["classroom"] == original["classroom"]

    async with open_client() as restarted:
        page = (await restarted.get("/api/history?limit=1", headers=student)).json()
        assert page["events"] == updated[:1]
        older = await restarted.get("/api/history", headers=student, params={"before_run": page["next_run_cursor"]})
        assert older.status_code == 200 and older.json()["events"] == updated[1:]
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT class_id FROM session_classes WHERE session_id=?", (extra,)).fetchone() == (
            original["classroom"]["id"],
        )
