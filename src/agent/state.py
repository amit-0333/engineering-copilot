import operator
from typing import Annotated, TypedDict


class AgentState(TypedDict, total=False):
    """Shared memory of the graph. Each node reads it and returns only the keys it changes."""
    question: str
    k: int
    route: str                 # set from Phase 2
    hits: list                 # retrieved chunks
    grade: str                 # set from Phase 3
    rewrite_count: int         # set from Phase 3
    answer: str
    refused_by_guard: bool
    citation_ok: bool
    faithfulness: str          # set from Phase 4
    prompt_tokens: int
    completion_tokens: int
    # operator.add means each node appends to the trace instead of replacing it
    trace: Annotated[list, operator.add]