from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.ast_guard.analysis import analyse
from app.catalog import catalog
from app.errors import AppError
from app.services.access import check_teacher_key, current_actor
from app.services.practice import evaluate

router = APIRouter(prefix="/api", tags=["practice"])


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NewSession(Input):
    problem_id: str = Field(max_length=64)
    request_id: UUID


class Evaluation(Input):
    code: str = Field(min_length=1, max_length=16 * 1024)
    request_id: UUID
    trace_case_id: str | None = Field(default=None, max_length=32)


class TeacherLogin(Input):
    key: str = Field(max_length=128)


class HintRequest(Input):
    request_id: UUID
    run_id: str = Field(max_length=64)


class VerifyRequest(Input):
    request_id: UUID
    prediction_id: str = Field(max_length=64)
    answer: str = Field(max_length=256)


class AdvanceRequest(Input):
    request_id: UUID
    version: int = Field(ge=0)


def ip_of(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/auth/anonymous", status_code=201)
def anonymous(request: Request, response: Response):
    state = request.app.state
    state.rates.check("anonymous:" + ip_of(request), 60)
    response.headers["Cache-Control"] = "no-store"
    return {"token": state.store.issue_token("student", state.settings.class_id), "role": "student"}


@router.post("/auth/teacher", status_code=201)
def teacher_login(body: TeacherLogin, request: Request, response: Response):
    state = request.app.state
    state.rates.check("teacher-auth:" + ip_of(request), 5)
    check_teacher_key(state.settings.teacher_key, body.key)
    response.headers["Cache-Control"] = "no-store"
    return {"token": state.store.issue_token("teacher", state.settings.class_id), "role": "teacher"}


@router.get("/teacher/summary")
def teacher_summary(class_id: str, request: Request):
    actor = current_actor(request, "teacher")
    if class_id != actor.class_id:
        raise AppError(403, "CLASS_FORBIDDEN", "此憑證只可存取所屬班級。")
    raise AppError(501, "SUMMARY_PENDING", "班級診斷將於後續階段開放。")


@router.post("/sessions", status_code=201)
def create_session(body: NewSession, request: Request):
    actor = current_actor(request, "student")
    state = request.app.state
    state.rates.check("create:" + actor.id, 20)
    problem = catalog.get(body.problem_id)
    if problem is None:
        raise AppError(404, "PROBLEM_NOT_FOUND", "找不到這個題型。")
    fingerprint = analyse(problem.starter_code).fingerprint
    session_id = state.store.create_session(actor, str(body.request_id), problem.id, problem.version, fingerprint)
    return {"session_id": session_id, "stage": "L1", "starter_code": problem.starter_code}


@router.post("/sessions/{session_id}/run")
def run_code(session_id: str, body: Evaluation, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return evaluate(request.app.state, current_actor(request, "student"), session_id, body, "run")


@router.post("/sessions/{session_id}/submit")
def submit_code(session_id: str, body: Evaluation, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return evaluate(request.app.state, current_actor(request, "student"), session_id, body, "submit")


@router.get("/sessions/{session_id}/history")
def session_history(session_id: str, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    actor = current_actor(request, "student")
    return {"events": request.app.state.store.history(actor, session_id), "score_factors": None}


@router.get("/history")
def student_history(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    actor = current_actor(request, "student")
    store = request.app.state.store
    return {"events": store.history(actor), "completed_problems": store.completed_problems(actor)}


def pending_tutor(request: Request, session_id: str):
    actor = current_actor(request, "student")
    request.app.state.store.get_session(session_id, actor)
    raise AppError(501, "TUTOR_PENDING", "三階提示與預測驗證將於後續階段開放。")


@router.post("/sessions/{session_id}/hint")
def hint(session_id: str, _body: HintRequest, request: Request):
    return pending_tutor(request, session_id)


@router.post("/sessions/{session_id}/verify")
def verify(session_id: str, _body: VerifyRequest, request: Request):
    return pending_tutor(request, session_id)


@router.post("/sessions/{session_id}/advance")
def advance(session_id: str, _body: AdvanceRequest, request: Request):
    return pending_tutor(request, session_id)
