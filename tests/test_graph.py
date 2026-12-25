from src.agent import graph
from src.generation.prompts import REFUSAL

HIT = {"title": "A", "url": "https://fastapi.tiangolo.com/a/", "text": "alpha",
       "source_type": "docs", "score": 0.8}


def fake_llm(messages):
    return {"text": "Use alpha [1].", "prompt_tokens": 10, "completion_tokens": 5}


def no_llm(messages):
    raise AssertionError("the model must not be called")


def test_graph_retrieves_then_generates(monkeypatch):
    monkeypatch.setattr(graph, "retrieve", lambda q, cfg, k: [HIT])
    out = graph.run_graph("what is alpha", llm=fake_llm)
    assert out["answer"] == "Use alpha [1]." and out["citation_ok"]
    assert [s["node"] for s in out["trace"]] == ["retrieve", "generate"]


def test_graph_skips_model_on_low_score(monkeypatch):
    monkeypatch.setattr(graph, "retrieve", lambda q, cfg, k: [{**HIT, "score": 0.5}])
    out = graph.run_graph("what is beta", llm=no_llm)
    assert out["answer"] == REFUSAL and out["refused_by_guard"]