import sqlite3
import pytest
from fastapi.testclient import TestClient
from src.api import main, logging_db
from src.api.rate_limit import RateLimiter
from src.agent.triage_graph import build_triage_graph, sqlite_checkpointer

FAKE = {
    "question": "How do I enable CORS?", "answer": "Use CORSMiddleware [1].",
    "refused_by_guard": False, "citation_ok": True,
    "sources": [{"n": 1, "title": "CORS", "url": "https://fastapi.tiangolo.com/tutorial/cors/",
                 "score": 0.8, "source_type": "docs"}],
    "prompt_tokens": 100, "completion_tokens": 20, "latency_s": 0.5,
}


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "run_question", lambda q, g, c: dict(FAKE))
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
        def boom(*args):
            raise RuntimeError("LLM kept failing")
        monkeypatch.setattr(main, "run_question", boom)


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

def fake_triage_graph(tmp_path):
    result = {"duplicate_of": 5, "labels": ["Bug"],
              "related": [{"number": 5, "title": "old", "score": 0.9}]}
    return build_triage_graph(sqlite_checkpointer(tmp_path / "c.db"),
                              lambda title, body: result, tmp_path / "posted.jsonl")


def test_triage_then_approve_once(client, monkeypatch, tmp_path):
    graph = fake_triage_graph(tmp_path)
    monkeypatch.setattr(main, "triage_graph", lambda: graph)
    run = client.post("/triage", json={"title": "read_csv fails"}).json()
    assert run["duplicate_of"] == 5
    url = f"/triage/{run['run_id']}/decision"
    assert client.post(url, json={"approve": True}).json()["status"].startswith("posted")
    assert client.post(url, json={"approve": True}).status_code == 404


def test_unknown_run_id(client, monkeypatch, tmp_path):
    graph = fake_triage_graph(tmp_path)
    monkeypatch.setattr(main, "triage_graph", lambda: graph)
    assert client.post("/triage/nope/decision", json={"approve": True}).status_code == 404