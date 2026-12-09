from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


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