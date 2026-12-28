from src.agent import graph
from src.agent.grading import GradeDecision
from src.generation.prompts import REFUSAL

HIT = {"title": "A", "url": "https://fastapi.tiangolo.com/a/", "text": "alpha",
       "source_type": "docs", "score": 0.8}


def fake_llm(messages):
    return {"text": "Use alpha [1].", "prompt_tokens": 10, "completion_tokens": 5}


def no_call(*args):
    raise AssertionError("must not be called")


def fake_rewriter(question, previous):
    return "new query", 4, 2


def test_loop_stops_after_two_rewrites(monkeypatch):
    queries = []

    def fake_retrieve(question, cfg, k):
        queries.append(question)
        return [HIT]

    monkeypatch.setattr(graph, "retrieve", fake_retrieve)
    out = graph.run_graph("alpha?", llm=no_call, rewriter=fake_rewriter,
                          grader=lambda q, h: (GradeDecision(relevant=False), 3, 1))
    assert queries == ["alpha?", "new query", "new query"]
    assert out["answer"] == REFUSAL and out["prompt_tokens"] == 17


def test_second_search_can_succeed(monkeypatch):
    verdicts = iter([False, True])
    monkeypatch.setattr(graph, "retrieve", lambda q, cfg, k: [HIT])
    out = graph.run_graph("alpha?", llm=fake_llm, rewriter=fake_rewriter,
                          grader=lambda q, h: (GradeDecision(relevant=next(verdicts)), 3, 1))
    assert out["answer"] == "Use alpha [1]."
    assert [s["node"] for s in out["trace"]].count("retrieve") == 2


def test_low_score_skips_the_grader_model(monkeypatch):
    monkeypatch.setattr(graph, "retrieve", lambda q, cfg, k: [{**HIT, "score": 0.5}])
    out = graph.run_graph("beta?", llm=no_call, grader=no_call, rewriter=fake_rewriter)
    assert out["answer"] == REFUSAL