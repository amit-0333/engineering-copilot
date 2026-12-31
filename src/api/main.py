import logging
import threading
import uuid
from contextlib import asynccontextmanager
from functools import lru_cache
from fastapi import FastAPI, HTTPException, Request
from langgraph.types import Command
from src.agent.service import run_question
from src.agent.triage_graph import build_triage_graph, sqlite_checkpointer
from src.api.logging_db import init_db, log_request
from src.api.rate_limit import RateLimiter
from src.api.schemas import (AskRequest, AskResponse, TriageRequest, TriageResponse,
                             DecisionRequest)
from src.config import RATE_LIMIT_PER_MIN, DAILY_CAP, PRICE_IN_PER_M, PRICE_OUT_PER_M
from src.generation.prompts import REFUSAL
from src.retrieval.retriever import retrieve, default_config

log = logging.getLogger("copilot")
limiter = RateLimiter(RATE_LIMIT_PER_MIN, 60)
daily = RateLimiter(DAILY_CAP, 86400)
decision_lock = threading.Lock()


@lru_cache(maxsize=1)
def triage_graph():
    return build_triage_graph(sqlite_checkpointer())


@asynccontextmanager
async def lifespan(app):
    init_db()
    try:
        # Load the embedding model and the index once, so the first user is not slow
        retrieve("warm up", default_config(), 1)
    except Exception as e:
        log.warning("Warm up failed: %s", e)
    yield


app = FastAPI(title="Engineering Knowledge Copilot", version="2.0", lifespan=lifespan)


def check_limits(request):
    client = request.client.host if request.client else "unknown"
    if not limiter.allow(client):
        raise HTTPException(status_code=429, detail="Too many requests. Try again in a minute.")
    if not daily.allow("global"):
        raise HTTPException(status_code=429, detail="The demo reached its daily limit. Please try again tomorrow.")


@app.get("/health")
def health():
    return {"status": "ok"}


# A plain def function runs in a worker thread, so the slow model calls do not block the server
@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, request: Request):
    check_limits(request)
    try:
        result = run_question(body.question.strip(), body.use_grader, body.use_checker)
    except (RuntimeError, SystemExit):
        raise HTTPException(status_code=503, detail="The language model is unavailable or over its limit. Try again later.")
    result["refused"] = REFUSAL.lower() in result["answer"].lower()
    result["cost_usd"] = round((result["prompt_tokens"] * PRICE_IN_PER_M
                                + result["completion_tokens"] * PRICE_OUT_PER_M) / 1e6, 6)
    log_request(result)
    return result


@app.post("/triage", response_model=TriageResponse)
def triage_issue(body: TriageRequest, request: Request):
    check_limits(request)
    run_id = uuid.uuid4().hex[:8]
    config = {"configurable": {"thread_id": run_id}}
    try:
        graph = triage_graph()
        graph.invoke({"title": body.title, "body": body.body}, config)
    except (RuntimeError, SystemExit):
        raise HTTPException(status_code=503, detail="Triage is unavailable: model limit or missing issue data.")
    state = graph.get_state(config).values
    return {"run_id": run_id, "comment": state["comment"], **state["result"]}


@app.post("/triage/{run_id}/decision")
def decide_triage(run_id: str, body: DecisionRequest):
    config = {"configurable": {"thread_id": run_id}}
    # The lock stops two clicks from posting twice
    with decision_lock:
        graph = triage_graph()
        if graph.get_state(config).next != ("approval",):
            raise HTTPException(status_code=404, detail="No paused run with that id.")
        final = graph.invoke(Command(resume="approve" if body.approve else "reject"), config)
    return {"status": final["status"]}