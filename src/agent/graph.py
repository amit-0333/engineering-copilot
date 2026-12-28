import time
from dataclasses import replace
from langgraph.graph import StateGraph, START, END
from src.agent.state import AgentState
from src.config import TOP_K
from src.generation.answer import generate_answer, format_sources
from src.generation.prompts import REFUSAL
from src.retrieval.retriever import retrieve, default_config

DECLINE = f"{REFUSAL} I can only help with questions about FastAPI."


def step(node, start, **extra):
    return [{"node": node, "seconds": round(time.time() - start, 3), **extra}]


def build_graph(llm=None, router=None):
    """Without a router this is the V1 pipeline. With one, the question is routed first."""

    def router_node(state):
        start = time.time()
        decision, tokens_in, tokens_out = router(state["question"])
        return {"route": decision.route,
                "trace": step("router", start, route=decision.route, reason=decision.reason,
                              prompt_tokens=tokens_in, completion_tokens=tokens_out)}

    def retrieve_node(state):
        start = time.time()
        cfg = default_config()
        if state.get("route") == "past_discussions_search":
            cfg = replace(cfg, source_filter="discussion")
        hits = retrieve(state["question"], cfg, state["k"])
        return {"hits": hits, "trace": step("retrieve", start)}

    def generate_node(state):
        start = time.time()
        result = generate_answer(state["question"], state["hits"], llm)
        return {**result, "trace": step("generate", start)}

    def decline_node(state):
        start = time.time()
        return {"hits": [], "answer": DECLINE, "refused_by_guard": False, "citation_ok": True,
                "prompt_tokens": 0, "completion_tokens": 0, "trace": step("decline", start)}

    graph = StateGraph(AgentState)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("generate", generate_node)
    if router is None:
        graph.add_edge(START, "retrieve")
    else:
        graph.add_node("router", router_node)
        graph.add_node("decline", decline_node)
        graph.add_edge(START, "router")
        # A conditional edge picks the next node from the state
        graph.add_conditional_edges("router", lambda state: state["route"], {
            "docs_question": "retrieve",
            "past_discussions_search": "retrieve",
            "out_of_scope": "decline",
        })
        graph.add_edge("decline", END)
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", END)
    return graph.compile()


def run_graph(question, k=TOP_K, llm=None, router=None):
    """Return the same fields as answer_question, plus route and trace."""
    start = time.time()
    state = build_graph(llm, router).invoke({"question": question, "k": k, "trace": []})
    result = {key: state[key] for key in ["question", "answer", "refused_by_guard",
                                          "citation_ok", "trace"]}
    # Token totals include the router call, so cost stays honest
    for key in ["prompt_tokens", "completion_tokens"]:
        result[key] = state[key] + sum(s.get(key, 0) for s in state["trace"] if s["node"] == "router")
    result["route"] = state.get("route")
    result["sources"] = format_sources(state["hits"])
    result["latency_s"] = round(time.time() - start, 2)
    return result