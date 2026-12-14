from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.services.access import current_actor
from app.services.classrooms import (
    create_class,
    current_class,
    join_class,
    list_classes,
    rename_class,
    rotate_invite,
    write_once,
)
from app.services.reporting import export_csv, summarize

router = APIRouter(prefix="/api", tags=["classrooms"])
PRIVATE = {"Cache-Control": "no-store"}


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID


class NamedClass(Change):
    name: str = Field(min_length=1, max_length=60)


class Join(Change):
    invite_code: str | None = Field(min_length=16, max_length=96)


class ReportFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: str = Field(min_length=1, max_length=128)
    problem_id: str | None = Field(default=None, max_length=64)
    date_from: date | None = None
    date_to: date | None = None


def private_actor(request, response, role):
    response.headers.update(PRIVATE)
    return current_actor(request, role)


@router.get("/classes/current")
def active_classroom(request: Request, response: Response):
    actor = private_actor(request, response, "student")
    with request.app.state.store.connection() as connection:
        return current_class(connection, actor)


@router.post("/classes/join")
def join_classroom(body: Join, request: Request, response: Response):
    actor = private_actor(request, response, "student")
    state = request.app.state
    state.rates.check("class-join:" + actor.id, 12)
    return write_once(state.store, actor, body.request_id, "join", (body.invite_code,), join_class)


@router.get("/teacher/classes")
def teacher_classes(request: Request, response: Response):
    actor = private_actor(request, response, "teacher")
    with request.app.state.store.connection() as connection:
        return {"classes": list_classes(connection, actor)}


def teacher_change(request, response, body, name, fields, operation):
    actor = private_actor(request, response, "teacher")
    state = request.app.state
    state.rates.check("class-write:" + actor.id, 20)
    return write_once(state.store, actor, body.request_id, name, fields, operation)


@router.post("/teacher/classes", status_code=201)
def new_classroom(body: NamedClass, request: Request, response: Response):
    return teacher_change(request, response, body, "create", (body.name,), create_class)


@router.post("/teacher/classes/{class_id}/rename")
def rename_classroom(class_id: str, body: NamedClass, request: Request, response: Response):
    return teacher_change(request, response, body, "rename", (class_id, body.name), rename_class)


@router.post("/teacher/classes/{class_id}/invite")
def classroom_invite(class_id: str, body: Change, request: Request, response: Response):
    return teacher_change(request, response, body, "invite", (class_id,), rotate_invite)


def teacher_report(request, filters):
    actor = current_actor(request, "teacher")
    state = request.app.state
    state.rates.check("class-report:" + actor.id, 40)
    with state.store.connection() as connection:
        connection.execute("BEGIN")
        return summarize(connection, actor, filters)


@router.get("/teacher/summary")
def teacher_summary(request: Request, response: Response, filters: Annotated[ReportFilter, Query()]):
    response.headers.update(PRIVATE)
    return teacher_report(request, filters)


@router.get("/teacher/export")
def teacher_export(request: Request, filters: Annotated[ReportFilter, Query()]):
    return Response(
        export_csv(teacher_report(request, filters)), media_type="text/csv",
        headers={**PRIVATE, "Content-Disposition": 'attachment; filename="thinkfirst-summary.csv"'},
    )
