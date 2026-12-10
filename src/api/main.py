import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from src.api.logging_db import init_db, log_request
from src.api.rate_limit import RateLimiter
from src.api.schemas import AskRequest, AskResponse
from src.config import RATE_LIMIT_PER_MIN, PRICE_IN_PER_M, PRICE_OUT_PER_M
from src.generation.answer import answer_question
from src.generation.prompts import REFUSAL
from src.retrieval.retriever import retrieve, default_config
from src.config import RATE_LIMIT_PER_MIN, DAILY_CAP, PRICE_IN_PER_M, PRICE_OUT_PER_M

log = logging.getLogger("copilot")
limiter = RateLimiter(RATE_LIMIT_PER_MIN, 60)
daily = RateLimiter(DAILY_CAP, 86400)


@asynccontextmanager
async def lifespan(app):
    init_db()
    try:
        # Load the embedding model and the index once, so the first user is not slow
        retrieve("warm up", default_config(), 1)
    except Exception as e:
        log.warning("Warm up failed: %s", e)
    yield


app = FastAPI(title="Engineering Knowledge Copilot", version="1.0", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


# A plain def function runs in a worker thread, so the slow model calls do not block the server
@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, request: Request):
    client = request.client.host if request.client else "unknown"
    if not limiter.allow(client):
        raise HTTPException(status_code=429, detail="Too many requests. Try again in a minute.")
    if not daily.allow("global"):
        raise HTTPException(status_code=429, detail="The demo reached its daily limit. Please try again tomorrow.")
    try:
        result = answer_question(body.question.strip())
    except (RuntimeError, SystemExit):
        raise HTTPException(status_code=503, detail="The language model is unavailable or over its limit. Try again later.")
    result["refused"] = REFUSAL.lower() in result["answer"].lower()
    result["cost_usd"] = round((result["prompt_tokens"] * PRICE_IN_PER_M
                                + result["completion_tokens"] * PRICE_OUT_PER_M) / 1e6, 6)
    log_request(result)
    return result