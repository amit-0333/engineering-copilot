from src.agent import graph
from src.agent.checking import CheckDecision
from src.generation.prompts import REFUSAL

HIT = {"title": "A", "url": "https://fastapi.tiangolo.com/a/", "text": "alpha",
       "source_type": "docs", "score": 0.8}


def fake_llm(messages):
    return {"text": "Use alpha [1].", "prompt_tokens": 10, "completion_tokens": 5}


def checker_with(*verdicts):
    results = iter(verdicts)
    return lambda q, h, a: (CheckDecision(supported=next(results)), 3, 1)


def run(monkeypatch, checker):
    monkeypatch.setattr(graph, "retrieve", lambda q, cfg, k: [HIT])
    return graph.run_graph("alpha?", llm=fake_llm, checker=checker)


def test_supported_answer_is_kept(monkeypatch):
    out = run(monkeypatch, checker_with(True))
    assert out["answer"] == "Use alpha [1]." and out["prompt_tokens"] == 13


def test_unsupported_answer_is_written_again(monkeypatch):
    out = run(monkeypatch, checker_with(False, True))
    assert [s["node"] for s in out["trace"]].count("regenerate") == 1
    assert out["prompt_tokens"] == 26


def test_second_failure_refuses_and_keeps_sources(monkeypatch):
    out = run(monkeypatch, checker_with(False, False))
    assert out["answer"] == REFUSAL and len(out["sources"]) == 1
    assert out["prompt_tokens"] == 26