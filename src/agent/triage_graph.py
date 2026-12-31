"""Triage graph with a human approval pause before anything is posted."""
import json
import sqlite3
from typing import TypedDict
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from src.config import ROOT
from src.triage.suggest import triage

CHECKPOINT_DB = ROOT / "logs" / "checkpoints.db"
POSTED_LOG = ROOT / "logs" / "posted_comments.jsonl"


class TriageState(TypedDict, total=False):
    title: str
    body: str
    result: dict
    comment: str
    approved: bool
    status: str


def write_comment(result):
    """Built from numbers and labels only, so issue text cannot slip into the comment."""
    lines = []
    if result["duplicate_of"]:
        lines.append(f"This looks like a duplicate of #{result['duplicate_of']}.")
    if result["labels"]:
        lines.append("Suggested labels: " + ", ".join(result["labels"]))
    if result["related"]:
        lines.append("Related issues: " + ", ".join(f"#{r['number']}" for r in result["related"][:3]))
    return "\n".join(lines) or "No suggestions for this issue."


def sqlite_checkpointer(path=CHECKPOINT_DB):
    path.parent.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(path, check_same_thread=False))


def build_triage_graph(checkpointer, triage_fn=triage, log_file=POSTED_LOG):

    def analyse_node(state):
        return {"result": triage_fn(state["title"], state["body"])}

    def propose_node(state):
        return {"comment": write_comment(state["result"])}

    def approval_node(state):
        # The graph stops here. This node runs again on resume, so it has no side effects
        answer = interrupt({"comment": state["comment"]})
        return {"approved": answer == "approve"}

    def post_node(state):
        log_file.parent.mkdir(parents=True, exist_ok=True)
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps({"title": state["title"], "comment": state["comment"]}) + "\n")
        return {"status": "posted (simulated)"}

    def discard_node(state):
        return {"status": "rejected, nothing posted"}

    graph = StateGraph(TriageState)
    graph.add_node("analyse", analyse_node)
    graph.add_node("propose_comment", propose_node)
    graph.add_node("approval", approval_node)
    graph.add_node("post", post_node)
    graph.add_node("discard", discard_node)
    graph.add_edge(START, "analyse")
    graph.add_edge("analyse", "propose_comment")
    graph.add_edge("propose_comment", "approval")
    graph.add_conditional_edges("approval", lambda s: "post" if s["approved"] else "discard",
                                ["post", "discard"])
    graph.add_edge("post", END)
    graph.add_edge("discard", END)
    return graph.compile(checkpointer=checkpointer)