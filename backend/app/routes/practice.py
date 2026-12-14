from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.ast_guard.analysis import analyse
from app.catalog import catalog
from app.errors import AppError
from app.services.access import check_teacher_key, current_actor
from app.services.history import HISTORY_LIMIT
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
    answer: str = Field(max_length=2048)


class AdvanceRequest(Input):
    request_id: UUID
    version: int = Field(ge=0)


class HistoryQuery(BaseModel):
    limit: int = Field(default=HISTORY_LIMIT, ge=1, le=HISTORY_LIMIT)
    before_run: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    before_learning: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{32}:[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$",
    )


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
def session_history(session_id: str, query: Annotated[HistoryQuery, Query()], request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    actor = current_actor(request, "student")
    store = request.app.state.store
    return store.history(actor, session_id, **query.model_dump())


@router.get("/history")
def student_history(query: Annotated[HistoryQuery, Query()], request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    actor = current_actor(request, "student")
    store = request.app.state.store
    return store.history(actor, **query.model_dump())


def tutor_actor(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    actor = current_actor(request, "student")
    request.app.state.rates.check("tutor:" + actor.id, 24)
    return actor


@router.get("/sessions/{session_id}/tutor")
def tutor_status(session_id: str, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return request.app.state.tutor.status(current_actor(request, "student"), session_id)


@router.post("/sessions/{session_id}/hint")
def hint(session_id: str, body: HintRequest, request: Request, response: Response):
    return request.app.state.tutor.hint(tutor_actor(request, response), session_id, body)


@router.post("/sessions/{session_id}/verify")
def verify(session_id: str, body: VerifyRequest, request: Request, response: Response):
    return request.app.state.tutor.verify(tutor_actor(request, response), session_id, body)


@router.post("/sessions/{session_id}/advance")
def advance(session_id: str, body: AdvanceRequest, request: Request, response: Response):
    return request.app.state.tutor.advance(tutor_actor(request, response), session_id, body)
