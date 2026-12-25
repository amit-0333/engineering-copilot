import time
from langgraph.graph import StateGraph, START, END
from src.agent.state import AgentState
from src.config import TOP_K
from src.generation.answer import generate_answer, format_sources
from src.retrieval.retriever import retrieve, default_config


def step(node, start):
    return [{"node": node, "seconds": round(time.time() - start, 3)}]


def build_graph(llm=None):
    """Same steps as V1: retrieve, then generate. Pass llm to replace the real model call."""

    def retrieve_node(state):
        start = time.time()
        hits = retrieve(state["question"], default_config(), state["k"])
        return {"hits": hits, "trace": step("retrieve", start)}

    def generate_node(state):
        start = time.time()
        result = generate_answer(state["question"], state["hits"], llm)
        return {**result, "trace": step("generate", start)}

    graph = StateGraph(AgentState)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("generate", generate_node)
    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", END)
    return graph.compile()


def run_graph(question, k=TOP_K, llm=None):
    """Return the same fields as answer_question, plus the trace."""
    start = time.time()
    state = build_graph(llm).invoke({"question": question, "k": k, "trace": []})
    keys = ["question", "answer", "refused_by_guard", "citation_ok",
            "prompt_tokens", "completion_tokens", "trace"]
    return {**{key: state[key] for key in keys},
            "sources": format_sources(state["hits"]),
            "latency_s": round(time.time() - start, 2)}