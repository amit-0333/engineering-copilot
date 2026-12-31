from typing import Optional
from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    use_grader: bool = False
    use_checker: bool = False


class SourceOut(BaseModel):
    n: int
    title: str
    url: str
    score: float
    source_type: str


class AskResponse(BaseModel):
    question: str
    answer: str
    refused: bool
    citation_ok: bool
    sources: list[SourceOut]
    latency_s: float
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    route: Optional[str] = None
    steps: list[dict] = []


class TriageRequest(BaseModel):
    title: str = Field(min_length=5, max_length=300)
    body: str = Field(default="", max_length=5000)


class RelatedOut(BaseModel):
    number: int
    title: str
    score: float


class TriageResponse(BaseModel):
    run_id: str
    comment: str
    duplicate_of: Optional[int]
    labels: list[str]
    related: list[RelatedOut]


class DecisionRequest(BaseModel):
    approve: bool