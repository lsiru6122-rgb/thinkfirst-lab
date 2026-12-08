from pathlib import Path
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, TypeAdapter

router = APIRouter(prefix="/api/problems", tags=["problems"])


class ProblemSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    category: str
    description: str
    difficulty: Literal["入門", "基礎", "進階"]


catalog_file = Path(__file__).resolve().parents[3] / "problems" / "catalog.json"
catalog = TypeAdapter(tuple[ProblemSummary, ...]).validate_json(catalog_file.read_bytes())


@router.get("")
async def list_problems() -> tuple[ProblemSummary, ...]:
    return catalog
