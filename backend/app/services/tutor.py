import json
import re
from hashlib import sha256
from uuid import uuid4

from app.ast_guard.leaks import Wording, guard
from app.catalog import catalog
from app.config import PROJECT, Settings
from app.errors import AppError
from app.services.learning import read_score
from app.services.store import Store, utc_now
from app.services.tutor_provider import ProviderFailure, TutorProvider
from app.services.tutor_state import GateState, RedisGate

MATERIAL = json.loads((PROJECT / "problems" / "tutor.json").read_bytes())
PROGRAM_PROMPT = "依這次執行的程式，這組輸入會回傳什麼？若執行出錯，請輸入「錯誤」。"
SPEC_PROMPT = "依題目要求，這組輸入應回傳什麼？"


def gate_state(connection, session_id):
    row = connection.execute("SELECT * FROM tutor_state WHERE session_id=?", (session_id,)).fetchone()
    if row is None:
        return GateState()
    return GateState(row["stage"], row["version"], row["prediction_id"], bool(row["verified"]), row["cooldown_until"])


def active_hint(connection, state):
    if not state.prediction_id:
        return None
    return connection.execute("SELECT * FROM tutor_hints WHERE prediction_id=?", (state.prediction_id,)).fetchone()


def practice_snapshot(connection, session):
    state = gate_state(connection, session["id"])
    hint = active_hint(connection, state)
    run = connection.execute(
        "SELECT claim_id FROM attempts JOIN attempt_learning USING(claim_id)"
        " WHERE session_id=? AND finished_at IS NOT NULL ORDER BY finished_at DESC LIMIT 1", (session["id"],),
    ).fetchone()
    completed = session["completed_at"] is not None
    payload = json.loads(hint["payload"]) if hint else None
    return {
        "stage": f"L{state.stage}", "version": state.version, "prediction_id": state.prediction_id or None,
        "hint": payload, "source": payload["source"] if payload else None,
        "cooldown_until": state.cooldown_until or None, "verified": state.verified,
        "can_advance": state.verified and state.stage < 3 and not completed,
        "run_id": run["claim_id"] if run else None, "completed": completed,
        "score_factors": read_score(connection, session["id"]) if completed else None,
    }


def parse_answer(text):
    value = text.strip()
    if value in {"錯誤", "error"}:
        return "錯誤"
    if re.fullmatch(r"[+-]?[0-9]{1,18}", value):
        return int(value)
    try:
        decoded = json.loads(value)
    except (ValueError, RecursionError) as error:
        raise AppError(400, "INVALID_PREDICTION", "請輸入整數、整數列表、null 或「錯誤」。") from error
    if decoded is None or (isinstance(decoded, list) and len(decoded) <= 100 and all(type(part) is int for part in decoded)):
        return decoded
    raise AppError(400, "INVALID_PREDICTION", "請輸入整數、整數列表、null 或「錯誤」。")


def prediction(problem, stage, evidence):
    if stage == 2 and (probe := evidence["counterexample"]):
        answer = "錯誤" if probe["status"] == "runtime_error" else probe["actual"]
        return probe["args"], "sandbox_counterexample", PROGRAM_PROMPT, answer
    if stage < 3:
        witnessed = next((item for item in evidence["public"] if item["status"] in {"failed", "runtime_error"}), None)
        if witnessed:
            case = next(case for case in problem.public_cases if case.id == witnessed["case_id"])
            answer = "錯誤" if witnessed["status"] == "runtime_error" else witnessed["actual"]
            return case.args, "public_case", PROGRAM_PROMPT, answer
    case = problem.public_cases[-1] if stage == 3 else problem.public_cases[0]
    return case.args, "public_spec", SPEC_PROMPT, case.expected


def provider_context(problem, stage, risks, args, material, prompt):
    return {
        "statement": problem.statement, "stage": f"L{stage}",
        "candidate_risks": [{"rule_id": risk["rule_id"], "line": risk["line"]} for risk in risks],
        "public_input": args, "question_choices": material["questions"], "explanation_steps": material["steps"],
        "prediction_prompt": prompt,
    }


class Tutor:
    def __init__(self, store: Store, settings: Settings):
        self.store = store
        self.gate = RedisGate(settings.redis_url)
        self.provider = TutorProvider(
            settings.tutor_ai_url, settings.tutor_ai_model, settings.tutor_ai_key, settings.tutor_ai_token_field,
        ) if settings.tutor_ai_url else None

    def status(self, actor, session_id):
        with self.store.connection() as connection:
            connection.execute("BEGIN")
            return practice_snapshot(connection, self.store.owner_session(connection, session_id, actor))

    def hint_content(self, problem, stage, evidence, prior):
        material = MATERIAL[problem.id][stage - 1]
        args, kind, prompt, answer = prediction(problem, stage, evidence)
        questions, steps = material["questions"], material["steps"]
        wording = Wording(question=questions[0], explanation="\n".join(steps), prediction_prompt=prompt)
        source, reason = "rules", "provider_disabled"
        if self.provider:
            try:
                response = self.provider.generate(provider_context(problem, stage, evidence["risks"], args, material, prompt))
                approved, reason = guard(problem.id, response, questions, steps, prompt, prior)
                if approved:
                    wording, source = approved, "ai"
            except ProviderFailure as error:
                reason = str(error)
        line = evidence["risks"][0]["line"] if stage == 1 and evidence["risks"] else None
        return {**wording.model_dump(), "input": args, "input_kind": kind, "source": source, "line": line}, answer, reason

    def hint(self, actor, session_id, body):
        request_id = str(body.request_id)
        signature = self.signature("hint", body.run_id)
        with self.store.connection(write=True) as connection:
            session = self.store.owner_session(connection, session_id, actor)
            if self.replayed(connection, session_id, request_id, signature):
                return practice_snapshot(connection, session)
            self.require_open(session)
            before = gate_state(connection, session_id)
            if active_hint(connection, before):
                self.record(connection, session_id, request_id, signature, {"kind": "replay", "stage": f"L{before.stage}"})
                return practice_snapshot(connection, session)
            row = connection.execute(
                "SELECT evidence FROM attempt_learning JOIN attempts USING(claim_id)"
                " WHERE session_id=? AND claim_id=? AND finished_at IS NOT NULL", (session_id, body.run_id),
            ).fetchone()
            if row is None:
                raise AppError(409, "RUN_REQUIRED", "請先在這次練習執行程式，再索取提示。")
            prior = []
            for item in connection.execute("SELECT payload FROM tutor_hints WHERE session_id=? ORDER BY stage", (session_id,)):
                content = json.loads(item["payload"])
                prior.extend(content[key] for key in ("question", "explanation", "prediction_prompt"))
        self.gate.ready()
        payload, answer, reason = self.hint_content(catalog[session["problem_id"]], before.stage, json.loads(row["evidence"]), prior)

        with self.store.connection(write=True) as connection:
            session = self.store.owner_session(connection, session_id, actor)
            if self.replayed(connection, session_id, request_id, signature):
                return practice_snapshot(connection, session)
            self.require_open(session)
            state = gate_state(connection, session_id)
            if active_hint(connection, state) and state.stage == before.stage:
                self.record(connection, session_id, request_id, signature, {"kind": "replay", "stage": f"L{state.stage}"})
                return practice_snapshot(connection, session)
            if state != before:
                raise AppError(409, "TUTOR_VERSION_CONFLICT", "提示進度已變更，請重新索取。")
            prediction_id = uuid4().hex
            after = self.gate.apply(session_id, state, "hint", prediction_id)
            connection.execute(
                "INSERT INTO tutor_hints(session_id,stage,prediction_id,payload,answer) VALUES (?,?,?,?,?)",
                (session_id, after.stage, prediction_id, json.dumps(payload, ensure_ascii=False), json.dumps(answer, ensure_ascii=False)),
            )
            self.save_state(connection, session_id, after)
            self.record(connection, session_id, request_id, signature, {
                "kind": "hint", "stage": f"L{after.stage}", "source": payload["source"], "guard_result": reason,
                "input_kind": payload["input_kind"],
            })
            return practice_snapshot(connection, session)

    def verify(self, actor, session_id, body):
        return self.change(actor, session_id, body, "verify")

    def advance(self, actor, session_id, body):
        return self.change(actor, session_id, body, "advance")

    def change(self, actor, session_id, body, action):
        request_id = str(body.request_id)
        signature = self.signature(action, *(
            (body.prediction_id, body.answer) if action == "verify" else (body.version,)
        ))
        with self.store.connection(write=True) as connection:
            session = self.store.owner_session(connection, session_id, actor)
            existing = self.replayed(connection, session_id, request_id, signature)
            if existing:
                snapshot = practice_snapshot(connection, session)
                return dict(snapshot, correct=existing["correct"]) if action == "verify" else snapshot
            self.require_open(session)
            state = gate_state(connection, session_id)
            if action == "verify":
                hint = active_hint(connection, state)
                if not hint or body.prediction_id != state.prediction_id:
                    raise AppError(409, "PREDICTION_NOT_CURRENT", "請先取得目前階段的預測題。")
                correct = parse_answer(body.answer) == json.loads(hint["answer"])
                after = self.gate.apply(session_id, state, action, body.prediction_id, correct)
                first = hint["attempts"] == 0
                connection.execute(
                    "UPDATE tutor_hints SET first_correct=COALESCE(first_correct,?), attempts=attempts+1, verified_at=?"
                    " WHERE prediction_id=?", (correct, utc_now() if correct else None, body.prediction_id),
                )
                event = {"kind": "verify", "stage": f"L{state.stage}", "correct": correct, "first_attempt": first}
            else:
                after = self.gate.apply(session_id, state, action, body.version)
                event = {"kind": "advance", "stage": f"L{after.stage}"}
            self.save_state(connection, session_id, after)
            self.record(connection, session_id, request_id, signature, event)
            snapshot = practice_snapshot(connection, session)
            return dict(snapshot, correct=event["correct"]) if action == "verify" else snapshot

    @staticmethod
    def signature(action, *values):
        return sha256(json.dumps((action, *values)).encode()).hexdigest()

    @staticmethod
    def require_open(session):
        if session["completed_at"]:
            raise AppError(409, "SESSION_COMPLETED", "這次練習已完成，請另開練習。")

    @staticmethod
    def replayed(connection, session_id, request_id, signature):
        existing = connection.execute(
            "SELECT signature,event FROM tutor_actions WHERE session_id=? AND request_id=?", (session_id, request_id),
        ).fetchone()
        if existing and signature != existing["signature"]:
            raise AppError(409, "REQUEST_CONFLICT", "這個請求編號已用於另一項操作。")
        return json.loads(existing["event"]) if existing else None

    @staticmethod
    def save_state(connection, session_id, state):
        connection.execute(
            "INSERT INTO tutor_state VALUES (?,?,?,?,?,?) ON CONFLICT(session_id) DO UPDATE SET"
            " stage=excluded.stage,version=excluded.version,prediction_id=excluded.prediction_id,"
            " verified=excluded.verified,cooldown_until=excluded.cooldown_until",
            (session_id, state.stage, state.version, state.prediction_id, state.verified, state.cooldown_until),
        )

    @staticmethod
    def record(connection, session_id, request_id, signature, event):
        connection.execute(
            "INSERT INTO tutor_actions VALUES (?,?,?,?,?)", (session_id, request_id, signature, json.dumps(event), utc_now()),
        )
