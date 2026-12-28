from src.agent import graph
from src.agent.router import parse_decision, RouteDecision

HIT = {"title": "A", "url": "https://github.com/fastapi/fastapi/discussions/1", "text": "alpha",
       "source_type": "discussion", "score": 0.8}


def fake_llm(messages):
    return {"text": "Use alpha [1].", "prompt_tokens": 10, "completion_tokens": 5}


def fixed_router(route):
    return lambda question: (RouteDecision(route=route), 7, 3)


def test_bad_reply_falls_back_to_docs():
    assert parse_decision("no json here").route == "docs_question"
    assert parse_decision('{"route": "banana"}').reason == "unparsed"


def test_out_of_scope_skips_retrieval(monkeypatch):
    def no_retrieve(*args):
        raise AssertionError("retrieval must not run")

    monkeypatch.setattr(graph, "retrieve", no_retrieve)
    out = graph.run_graph("cook rice", router=fixed_router("out_of_scope"))
    assert out["answer"] == graph.DECLINE and out["sources"] == []
    assert out["prompt_tokens"] == 7


def test_discussion_route_filters_sources(monkeypatch):
    seen = {}

    def fake_retrieve(question, cfg, k):
        seen["filter"] = cfg.source_filter
        return [HIT]

    monkeypatch.setattr(graph, "retrieve", fake_retrieve)
    out = graph.run_graph("past threads", llm=fake_llm, router=fixed_router("past_discussions_search"))
    assert seen["filter"] == "discussion"
    assert out["prompt_tokens"] == 17 and out["route"] == "past_discussions_search"