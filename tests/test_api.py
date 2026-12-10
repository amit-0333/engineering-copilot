import sqlite3
import pytest
from fastapi.testclient import TestClient
from src.api import main, logging_db
from src.api.rate_limit import RateLimiter

FAKE = {
    "question": "How do I enable CORS?", "answer": "Use CORSMiddleware [1].",
    "refused_by_guard": False, "citation_ok": True,
    "sources": [{"n": 1, "title": "CORS", "url": "https://fastapi.tiangolo.com/tutorial/cors/",
                 "score": 0.8, "source_type": "docs"}],
    "prompt_tokens": 100, "completion_tokens": 20, "latency_s": 0.5,
}


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "answer_question", lambda q: dict(FAKE))
    monkeypatch.setattr(logging_db, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(main, "limiter", RateLimiter(100))
    logging_db.init_db()
    # Not used as a context manager, so the model warm up is skipped in tests
    return TestClient(main.app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_ask_returns_answer_and_sources(client):
    r = client.post("/ask", json={"question": "How do I enable CORS?"})
    assert r.status_code == 200
    body = r.json()
    assert body["answer"].startswith("Use CORSMiddleware")
    assert body["sources"][0]["url"].endswith("/cors/")
    assert body["refused"] is False
    assert body["cost_usd"] > 0


def test_short_question_is_rejected(client):
    assert client.post("/ask", json={"question": "hi"}).status_code == 422


def test_missing_question_is_rejected(client):
    assert client.post("/ask", json={}).status_code == 422


def test_rate_limit(client, monkeypatch):
    monkeypatch.setattr(main, "limiter", RateLimiter(2))
    codes = [client.post("/ask", json={"question": "How do I enable CORS?"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_llm_failure_returns_503(client, monkeypatch):
    def boom(q):
        raise RuntimeError("LLM kept failing")
    monkeypatch.setattr(main, "answer_question", boom)
    assert client.post("/ask", json={"question": "How do I enable CORS?"}).status_code == 503


def test_request_is_logged(client, tmp_path):
    client.post("/ask", json={"question": "How do I enable CORS?"})
    con = sqlite3.connect(tmp_path / "test.db")
    rows = con.execute("SELECT question, refused, latency_s FROM requests").fetchall()
    con.close()
    assert rows == [("How do I enable CORS?", 0, 0.5)]

def test_daily_cap(client, monkeypatch):
    monkeypatch.setattr(main, "daily", RateLimiter(1, 86400))
    codes = [client.post("/ask", json={"question": "How do I enable CORS?"}).status_code for _ in range(2)]
    assert codes == [200, 429]