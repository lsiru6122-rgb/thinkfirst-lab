import json

from app.errors import AppError

HISTORY_LIMIT = 100


def cursor_error():
    return AppError(400, "HISTORY_CURSOR_INVALID", "無法繼續讀取這頁紀錄，請重新載入學習歷程。")


def runs_page(connection, actor_id, session_id, limit, before_run):
    params = {"owner": actor_id, "session": session_id, "limit": limit + 1, "when": None, "run": before_run}
    if before_run is not None:
        row = connection.execute(
            """
            SELECT a.finished_at FROM attempts a JOIN sessions s ON s.id=a.session_id
            WHERE a.claim_id=:run AND a.finished_at IS NOT NULL
              AND s.owner=:owner AND (:session IS NULL OR s.id=:session)
            """,
            params,
        ).fetchone()
        if row is None:
            raise cursor_error()
        params["when"] = row["finished_at"]

    rows = connection.execute(
        """
        SELECT s.id AS session_id, s.problem_id, s.completed_at, a.claim_id AS run_id,
               a.mode, a.finished_at, a.summary, scores.factors
        FROM attempts a JOIN sessions s ON s.id=a.session_id
        LEFT JOIN scores ON scores.session_id=s.id AND a.finished_at=s.completed_at
        WHERE s.owner=:owner AND (:session IS NULL OR s.id=:session) AND a.finished_at IS NOT NULL
          AND (:when IS NULL OR (a.finished_at, a.claim_id) < (:when, :run))
        ORDER BY a.finished_at DESC, a.claim_id DESC LIMIT :limit
        """,
        params,
    ).fetchall()
    page = [
        {
            **{key: row[key] for key in row.keys() if key not in {"summary", "factors"}},
            **json.loads(row["summary"]),
            "score_factors": json.loads(row["factors"]) if row["factors"] else None,
        }
        for row in rows[:limit]
    ]
    return page, rows[limit - 1]["run_id"] if len(rows) > limit else None


def learning_page(connection, actor_id, session_id, limit, before_learning):
    params = {"owner": actor_id, "session": session_id, "limit": limit + 1, "when": None,
              "event_session": None, "event_request": None}
    if before_learning is not None:
        params["event_session"], params["event_request"] = before_learning.split(":", maxsplit=1)
        row = connection.execute(
            """
            SELECT t.created_at FROM tutor_actions t JOIN sessions s ON s.id=t.session_id
            WHERE t.session_id=:event_session AND t.request_id=:event_request
              AND json_extract(t.event, '$.kind') <> 'replay'
              AND s.owner=:owner AND (:session IS NULL OR s.id=:session)
            """,
            params,
        ).fetchone()
        if row is None:
            raise cursor_error()
        params["when"] = row["created_at"]

    rows = connection.execute(
        """
        SELECT t.session_id, s.problem_id, t.request_id, t.created_at, t.event
        FROM tutor_actions t JOIN sessions s ON s.id=t.session_id
        WHERE s.owner=:owner AND (:session IS NULL OR s.id=:session)
          AND json_extract(t.event, '$.kind') <> 'replay'
          AND (:when IS NULL OR (t.created_at, t.session_id, t.request_id) < (:when, :event_session, :event_request))
        ORDER BY t.created_at DESC, t.session_id DESC, t.request_id DESC LIMIT :limit
        """,
        params,
    ).fetchall()
    page = [
        {**{key: row[key] for key in row.keys() if key != "event"}, **json.loads(row["event"])}
        for row in rows[:limit]
    ]
    tail = rows[limit - 1] if len(rows) > limit else None
    return page, f"{tail['session_id']}:{tail['request_id']}" if tail is not None else None
