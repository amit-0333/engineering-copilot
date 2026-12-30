import time
from dataclasses import replace
from langgraph.graph import StateGraph, START, END
from src.agent.checking import make_strict
from src.agent.grading import rewrite
from src.agent.state import AgentState
from src.config import TOP_K
from src.generation.answer import generate_answer, format_sources, should_refuse
from src.generation.prompts import REFUSAL
from src.retrieval.retriever import retrieve, default_config

DECLINE = f"{REFUSAL} I can only help with questions about FastAPI."
MAX_REWRITES = 2


def step(node, start, **extra):
    return [{"node": node, "seconds": round(time.time() - start, 3), **extra}]


def stop_result(text, state=None):
    state = state or {}
    # Keep tokens already spent on answers that were thrown away
    return {"answer": text, "refused_by_guard": False, "citation_ok": True,
            "prompt_tokens": state.get("prompt_tokens", 0),
            "completion_tokens": state.get("completion_tokens", 0)}


def build_graph(llm=None, router=None, grader=None, rewriter=None, checker=None):
    """With no router, grader or checker this is the V1 pipeline."""
    rewriter = rewriter or rewrite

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
        query = state.get("query") or state["question"]
        hits = retrieve(query, cfg, state["k"])
        return {"hits": hits, "trace": step("retrieve", start, query=query,
                                            urls=[h["url"] for h in hits])}

    def grader_node(state):
        start = time.time()
        if should_refuse(state["hits"]):
            # The score guard already says no, so no tokens are spent
            relevant, reason, tokens_in, tokens_out = False, "low score", 0, 0
        else:
            decision, tokens_in, tokens_out = grader(state["question"], state["hits"])
            relevant, reason = decision.relevant, decision.reason
        return {"grade": "relevant" if relevant else "not_relevant",
                "trace": step("grader", start, relevant=relevant, reason=reason,
                              prompt_tokens=tokens_in, completion_tokens=tokens_out)}

    def rewriter_node(state):
        start = time.time()
        previous = state.get("query") or state["question"]
        query, tokens_in, tokens_out = rewriter(state["question"], previous)
        return {"query": query, "rewrite_count": state.get("rewrite_count", 0) + 1,
                "trace": step("rewriter", start, query=query,
                              prompt_tokens=tokens_in, completion_tokens=tokens_out)}

    def generate_node(state):
        start = time.time()
        result = generate_answer(state["question"], state["hits"], llm)
        return {**result, "trace": step("generate", start)}

    def checker_node(state):
        start = time.time()
        decision, tokens_in, tokens_out = checker(state["question"], state["hits"], state["answer"])
        return {"faithfulness": "supported" if decision.supported else "unsupported",
                "trace": step("checker", start, supported=decision.supported, reason=decision.reason,
                              prompt_tokens=tokens_in, completion_tokens=tokens_out)}

    def regenerate_node(state):
        start = time.time()
        result = generate_answer(state["question"], state["hits"], make_strict(llm))
        for key in ["prompt_tokens", "completion_tokens"]:
            result[key] += state[key]
        return {**result, "regenerated": True, "trace": step("regenerate", start)}

    def decline_node(state):
        start = time.time()
        return {"hits": [], **stop_result(DECLINE), "trace": step("decline", start)}

    def give_up_node(state):
        start = time.time()
        return {**stop_result(REFUSAL, state), "trace": step("give_up", start)}

    def after_grade(state):
        if state["grade"] == "relevant":
            return "generate"
        if state.get("rewrite_count", 0) < MAX_REWRITES:
            return "rewriter"
        return "give_up"

    def after_answer(state):
        # A refusal has no claims to check
        return END if REFUSAL.lower() in state["answer"].lower() else "checker"

    def after_check(state):
        if state["faithfulness"] == "supported":
            return END
        return "give_up" if state.get("regenerated") else "regenerate"

    graph = StateGraph(AgentState)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("generate", generate_node)
    if grader is not None or checker is not None:
        graph.add_node("give_up", give_up_node)
        graph.add_edge("give_up", END)

    if router is None:
        graph.add_edge(START, "retrieve")
    else:
        graph.add_node("router", router_node)
        graph.add_node("decline", decline_node)
        graph.add_edge(START, "router")
        graph.add_conditional_edges("router", lambda state: state["route"], {
            "docs_question": "retrieve",
            "past_discussions_search": "retrieve",
            "out_of_scope": "decline",
        })
        graph.add_edge("decline", END)

    if grader is None:
        graph.add_edge("retrieve", "generate")
    else:
        graph.add_node("grader", grader_node)
        graph.add_node("rewriter", rewriter_node)
        graph.add_edge("retrieve", "grader")
        graph.add_conditional_edges("grader", after_grade, ["generate", "rewriter", "give_up"])
        graph.add_edge("rewriter", "retrieve")

    if checker is None:
        graph.add_edge("generate", END)
    else:
        graph.add_node("checker", checker_node)
        graph.add_node("regenerate", regenerate_node)
        graph.add_conditional_edges("generate", after_answer, ["checker", END])
        graph.add_conditional_edges("regenerate", after_answer, ["checker", END])
        graph.add_conditional_edges("checker", after_check, ["regenerate", "give_up", END])
    return graph.compile()


def run_graph(question, k=TOP_K, llm=None, router=None, grader=None, rewriter=None, checker=None):
    """Return the same fields as answer_question, plus route and trace."""
    start = time.time()
    graph = build_graph(llm, router, grader, rewriter, checker)
    state = graph.invoke({"question": question, "k": k, "trace": []})
    result = {key: state[key] for key in ["question", "answer", "refused_by_guard",
                                          "citation_ok", "trace"]}
    # Add the router, grader, rewriter and checker tokens so cost stays honest
    for key in ["prompt_tokens", "completion_tokens"]:
        result[key] = state[key] + sum(s.get(key, 0) for s in state["trace"])
    result["route"] = state.get("route")
    result["sources"] = format_sources(state["hits"])
    result["latency_s"] = round(time.time() - start, 2)
    return result