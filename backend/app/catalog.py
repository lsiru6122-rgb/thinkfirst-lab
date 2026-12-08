from typing import Literal

from pydantic import BaseModel, ConfigDict, TypeAdapter

from app.config import PROJECT

ScalarResult = int | list[int] | None


class ProblemSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    title: str
    category: str
    description: str
    difficulty: Literal["入門", "基礎", "進階"]


class PublicCase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    label: str
    args: list[int | list[int] | list[list[int]]]
    expected: int | list[int]


class Problem(ProblemSummary):
    version: int
    statement: str
    input_spec: str
    output_spec: str
    function_name: str
    parameters: list[str]
    error_category: str
    knowledge_points: list[str]
    starter_code: str
    public_cases: list[PublicCase]
    trace_case_id: str

    def summary(self) -> ProblemSummary:
        return ProblemSummary.model_validate(self.model_dump(include=set(ProblemSummary.model_fields)))


items = TypeAdapter(list[Problem]).validate_json((PROJECT / "problems" / "catalog.json").read_bytes())
catalog = {item.id: item for item in items}
