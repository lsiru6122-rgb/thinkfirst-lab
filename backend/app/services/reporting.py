import csv
import io
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta, timezone

from app.catalog import catalog
from app.errors import AppError
from app.services.classrooms import scoped_class

MIN_LEARNERS = 3
REPORT_TZ = timezone(timedelta(hours=8))
ERRORS = {
    "failed": "測資回傳不符",
    "syntax_error": "Python 語法錯誤",
    "runtime_error": "執行期錯誤",
    "timeout": "執行逾時",
    "memory_limit": "超過記憶體限制",
    "output_limit": "超過輸出限制",
    "restricted": "隔離限制",
}
LEVELS = ("未使用", "L1", "L2", "L3")


def date_bound(day):
    return datetime.combine(day, time.min, REPORT_TZ).astimezone(UTC).isoformat()


def ratio(part, total):
    return part / total if total else None


def report_rows(connection, actor, filters):
    if filters.problem_id is not None and filters.problem_id not in catalog:
        raise AppError(400, "INVALID_PROBLEM", "請選擇有效的題目。")
    first, last = filters.date_from, filters.date_to
    if first and last and first > last:
        raise AppError(400, "INVALID_DATE_RANGE", "開始日期應早於或等於結束日期。")
    try:
        start = date_bound(first) if first else None
        stop = date_bound(last + timedelta(days=1)) if last and last < date.max else None
    except OverflowError as error:
        raise AppError(400, "INVALID_DATE_RANGE", "日期超出可查詢範圍。") from error
    return connection.execute(
        """
        SELECT s.id, s.owner, s.problem_id, s.completed_at,
            COALESCE((SELECT MAX(h.stage) FROM tutor_hints h WHERE h.session_id=s.id), 0) AS stage,
            (SELECT COUNT(h.first_correct) FROM tutor_hints h WHERE h.session_id=s.id) AS answered,
            COALESCE((SELECT SUM(h.first_correct) FROM tutor_hints h WHERE h.session_id=s.id), 0) AS correct,
            (SELECT json_extract(a.summary, '$.status') FROM attempts a
                WHERE a.session_id=s.id AND a.finished_at IS NOT NULL
                AND json_extract(a.summary, '$.status') IN (
                    'failed','syntax_error','runtime_error','timeout','memory_limit','output_limit','restricted'
                ) ORDER BY a.finished_at, a.claim_id LIMIT 1) AS first_error,
            COALESCE((SELECT SUM(l.effective) FROM attempts a JOIN attempt_learning l USING(claim_id)
                WHERE a.session_id=s.id), 0) AS effective_changes,
            json_extract(score.factors, '$.score') AS score
        FROM sessions s JOIN actors a ON a.id=s.owner
        LEFT JOIN session_classes placement ON placement.session_id=s.id
        LEFT JOIN scores score ON score.session_id=s.id
        WHERE a.role='student' AND a.class_id=:scope AND COALESCE(placement.class_id, a.class_id)=:class_id
          AND (:problem IS NULL OR s.problem_id=:problem)
          AND (:start IS NULL OR s.started_at>=:start) AND (:stop IS NULL OR s.started_at<:stop)
        """,
        {"scope": actor.class_id, "class_id": filters.class_id, "problem": filters.problem_id, "start": start, "stop": stop},
    ).fetchall()


def error_categories(rows):
    errors = [row for row in rows if row["first_error"] in ERRORS]
    counts = Counter(row["first_error"] for row in errors)
    controls = {}
    for row in errors:
        group = controls.setdefault((row["first_error"], row["problem_id"]), [])
        group.append(row)
    categories = []
    for key, count in counts.most_common():
        problems = []
        for (kind, problem_id), group in sorted(controls.items()):
            if kind == key and len({row["owner"] for row in group}) >= MIN_LEARNERS:
                title = catalog[problem_id].title if problem_id in catalog else problem_id
                problems.append({"id": problem_id, "title": title, "sessions": len(group)})
        categories.append({"id": key, "label": ERRORS[key], "sessions": count, "rate": ratio(count, len(errors)), "problems": problems})
    return categories, len(errors)


def summarize(connection, actor, filters):
    classroom = scoped_class(connection, actor, filters.class_id)
    rows = report_rows(connection, actor, filters)
    learners = len({row["owner"] for row in rows})
    report = {
        "classroom": classroom, "filters": filters.model_dump(mode="json"), "minimum_learners": MIN_LEARNERS,
        "status": "empty" if not rows else "small_sample",
        "counts": {"learners": learners, "sessions": len(rows)}, "outcomes": None,
    }
    if learners < MIN_LEARNERS:
        return report

    completed = [row for row in rows if row["completed_at"]]
    unassisted = sum(row["stage"] == 0 for row in completed)
    stages = Counter(row["stage"] for row in rows)
    categories, error_denominator = error_categories(rows)
    scores = [row for row in rows if row["score"] is not None]
    answers = [row for row in rows if row["answered"]]
    answered = sum(row["answered"] for row in answers)
    participants = len({row["owner"] for row in answers})
    correct = sum(row["correct"] for row in answers) if participants >= MIN_LEARNERS else None
    report.update(status="ready", outcomes={
        "completed": len(completed), "completion_rate": ratio(len(completed), len(rows)),
        "unassisted": unassisted, "unassisted_rate": ratio(unassisted, len(completed)),
        "effective_changes": sum(row["effective_changes"] for row in rows),
        "scores": {
            "sessions": len(scores),
            "mean": round(sum(row["score"] for row in scores) / len(scores), 1)
            if len({row["owner"] for row in scores}) >= MIN_LEARNERS else None,
        },
        "predictions": {"answered": answered, "correct": correct, "rate": ratio(correct, answered) if correct is not None else None},
        "hints": [{"level": level, "sessions": stages[i]} for i, level in enumerate(LEVELS)],
        "errors": categories, "error_denominator": error_denominator,
    })
    return report


def csv_cell(value):
    if isinstance(value, str) and (value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n"))):
        return "'" + value
    return value


def export_csv(report):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    filters = report["filters"]
    counts = report["counts"]
    rows = [
        ("類別", "項目", "值", "分母"), ("篩選", "班級", report["classroom"]["name"]),
        ("篩選", "題目", catalog[filters["problem_id"]].title if filters["problem_id"] else "全部"),
        ("篩選", "開始日期（UTC+8）", filters["date_from"]), ("篩選", "結束日期（UTC+8）", filters["date_to"]),
        ("樣本", "狀態", {"empty": "無練習", "small_sample": "樣本不足", "ready": "可統計"}[report["status"]]),
        ("樣本", "有練習的匿名人數", counts["learners"]), ("樣本", "已開始練習", counts["sessions"]),
    ]
    if outcomes := report["outcomes"]:
        complete = outcomes["completed"]
        predictions = outcomes["predictions"]
        scores = outcomes["scores"]
        rows.extend([
            ("成效", "已完成練習", complete), ("成效", "完成率", outcomes["completion_rate"], counts["sessions"]),
            ("成效", "無提示完成練習", outcomes["unassisted"]), ("成效", "無提示修復率", outcomes["unassisted_rate"], complete),
            ("成效", "有效修改次數", outcomes["effective_changes"]),
            ("成效", "思考指數平均", scores["mean"], scores["sessions"]),
            ("成效", "首答預測正確率", predictions["rate"], predictions["answered"]),
        ])
        rows.extend(("最高提示階", hint["level"], hint["sessions"], counts["sessions"]) for hint in outcomes["hints"])
        for error in outcomes["errors"]:
            rows.append(("首次錯誤", error["label"], error["sessions"], outcomes["error_denominator"]))
            rows.extend(("首次錯誤題目彙整", f"{error['label']} · {item['title']}", item["sessions"]) for item in error["problems"])
    writer.writerows([csv_cell(value) for value in row] for row in rows)
    return output.getvalue().encode("utf-8-sig")
