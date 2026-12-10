from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.catalog import ScalarResult
from app.config import Settings
from app.errors import AppError

CaseStatus = Literal[
    "passed", "failed", "syntax_error", "restricted", "runtime_error", "timeout", "memory_limit", "output_limit"
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ErrorInfo(Strict):
    type: str = Field(max_length=60)
    line: int | None


class TraceStep(Strict):
    line: int
    event: Literal["line", "call", "return", "condition", "loop"]
    function: str
    depth: int
    variables: dict
    condition: bool | None


class Trace(Strict):
    case_id: str
    steps: list[TraceStep] = Field(max_length=80)
    truncated: bool


class CaseResult(Strict):
    case_id: str
    status: CaseStatus
    actual: ScalarResult
    stdout: str = Field(max_length=16 * 1024)
    error: ErrorInfo | None
    elapsed_ms: float | None


class Counterexample(Strict):
    args: list[int | list[int] | list[list[int]]]
    expected: int | list[int]
    status: Literal["failed", "runtime_error"]
    actual: ScalarResult


class Result(Strict):
    public_results: list[CaseResult] = Field(max_length=12)
    trace: Trace
    passed: int = Field(ge=0)
    total: int = Field(ge=1)
    counterexample: Counterexample | None = None


class RunnerClient:
    def __init__(self, settings: Settings):
        self.url = settings.runner_url
        self.token = settings.runner_token

    def evaluate(self, problem_id: str, code: str, mode: str, trace_case_id: str) -> Result:
        if not self.url or len(self.token) < 32:
            raise self.unavailable()
        try:
            with httpx.Client(timeout=httpx.Timeout(62, connect=3), trust_env=False) as client:
                response = client.post(
                    self.url + "/evaluate",
                    headers={"Authorization": f"Bearer {self.token}"},
                    json={"problem_id": problem_id, "code": code, "mode": mode, "trace_case_id": trace_case_id},
                )
            if response.status_code == 429:
                raise AppError(429, "RUNNER_BUSY", "執行器目前忙碌，請稍後再試。", {"Retry-After": "5"})
            response.raise_for_status()
            return Result.model_validate_json(response.content)
        except (httpx.HTTPError, ValidationError) as error:
            raise self.unavailable() from error

    @staticmethod
    def unavailable():
        return AppError(503, "RUNNER_UNAVAILABLE", "隔離執行器目前無法使用，請確認 Docker 與執行服務。")
