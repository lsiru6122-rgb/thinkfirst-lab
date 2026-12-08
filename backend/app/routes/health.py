from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["system"])


class HealthStatus(BaseModel):
    status: Literal["ok"]


@router.get("/health")
async def health() -> HealthStatus:
    return HealthStatus(status="ok")
