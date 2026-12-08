from fastapi import APIRouter

from app.catalog import Problem, ProblemSummary, catalog
from app.errors import AppError

router = APIRouter(prefix="/api/problems", tags=["problems"])


@router.get("")
def list_problems() -> list[ProblemSummary]:
    return [item.summary() for item in catalog.values()]


@router.get("/{problem_id}")
def problem_detail(problem_id: str) -> Problem:
    if problem_id not in catalog:
        raise AppError(404, "PROBLEM_NOT_FOUND", "找不到這個題型。")
    return catalog[problem_id]
