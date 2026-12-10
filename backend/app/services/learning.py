import json
from decimal import ROUND_HALF_UP, Decimal

WEIGHTS = {None: Decimal("1"), 1: Decimal("1"), 2: Decimal("0.85"), 3: Decimal("0.70")}
RECOVERABLE = {"runtime_error", "timeout", "restricted", "memory_limit", "output_limit"}


def attempt_metrics(connection, session, claim, normalized, starter, cases, evidence, summary):
    previous = connection.execute(
        "SELECT normalized_ast, cases FROM attempt_learning"
        " JOIN attempts USING(claim_id) WHERE session_id=? ORDER BY finished_at DESC", (session["id"],),
    ).fetchall()
    counted = normalized is not None and normalized != starter and all(row["normalized_ast"] != normalized for row in previous)
    past_cases = [json.loads(row["cases"]) for row in previous]
    past_passes = {case for outcome in past_cases for case, status in outcome.items() if status == "passed"}
    added_pass = any(status == "passed" and case not in past_passes for case, status in cases.items())
    recovered = any(
        status in {"passed", "failed"} and past_cases[0].get(case) in RECOVERABLE
        and all(old.get(case) not in {"passed", "failed"} for old in past_cases)
        for case, status in cases.items()
    ) if past_cases else False
    effective = counted and (
        recovered or (added_pass and bool(previous)) or (not previous and summary["status"] == "passed")
    )
    connection.execute(
        "INSERT INTO attempt_learning VALUES (?, ?, ?, ?, ?, ?)",
        (claim, normalized, json.dumps(cases), json.dumps(evidence, ensure_ascii=False), counted, effective),
    )
    highest = connection.execute("SELECT MAX(stage) FROM tutor_hints WHERE session_id=?", (session["id"],)).fetchone()[0]
    return {"modified": counted, "effective": effective, "hint_stage": f"L{highest}" if highest else None}


def score_factors(stage, modified, effective, answered, first_correct):
    weight = WEIGHTS[stage]
    iterations = min(Decimal(1), Decimal(effective) / modified) if modified else Decimal(1)
    verification = Decimal(first_correct) / answered if answered else Decimal(int(stage is None))
    final = (100 * weight * iterations * verification).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return {
        "formula_version": "prd-v1", "score": int(final), "w": float(weight), "c_iter": float(iterations),
        "r_verify": float(verification), "modified": modified, "effective": effective,
        "answered": answered, "first_correct": first_correct, "hint_stage": f"L{stage}" if stage else None,
    }


def lock_score(connection, session_id):
    edits = connection.execute(
        "SELECT COALESCE(SUM(counted), 0), COALESCE(SUM(effective), 0)"
        " FROM attempt_learning JOIN attempts USING(claim_id) WHERE session_id=?", (session_id,),
    ).fetchone()
    predictions = connection.execute(
        "SELECT MAX(stage), COUNT(first_correct), COALESCE(SUM(first_correct), 0)"
        " FROM tutor_hints WHERE session_id=?", (session_id,),
    ).fetchone()
    factors = score_factors(predictions[0], *edits, predictions[1], predictions[2])
    connection.execute("INSERT INTO scores VALUES (?, ?)", (session_id, json.dumps(factors)))
    return factors


def read_score(connection, session_id):
    row = connection.execute("SELECT factors FROM scores WHERE session_id=?", (session_id,)).fetchone()
    return json.loads(row["factors"]) if row else None


def learning_events(connection, actor_id, session_id):
    rows = connection.execute(
        "SELECT tutor_actions.session_id, sessions.problem_id, request_id, created_at, event"
        " FROM tutor_actions JOIN sessions ON sessions.id=tutor_actions.session_id"
        " WHERE sessions.owner=? AND (? IS NULL OR sessions.id=?)"
        " AND json_extract(event, '$.kind') <> 'replay' ORDER BY created_at DESC LIMIT 100",
        (actor_id, session_id, session_id),
    )
    return [
        {**{key: row[key] for key in row.keys() if key != "event"}, **json.loads(row["event"])}
        for row in rows
    ]
