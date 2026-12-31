"""Run one question through the V2 graph and log every node."""
import json
import uuid
from datetime import datetime, timezone
from src.agent.checking import check_answer
from src.agent.graph import run_graph
from src.agent.grading import grade
from src.agent.router import classify
from src.config import ROOT

NODE_LOG = ROOT / "logs" / "node_runs.jsonl"


def log_nodes(question, trace):
    run_id = uuid.uuid4().hex[:8]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    NODE_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(NODE_LOG, "a", encoding="utf-8") as f:
        for entry in trace:
            f.write(json.dumps({"run_id": run_id, "ts": now, "question": question, **entry}) + "\n")


def run_question(question, use_grader=False, use_checker=False):
    result = run_graph(question, router=classify,
                       grader=grade if use_grader else None,
                       checker=check_answer if use_checker else None)
    log_nodes(question, result["trace"])
    result["steps"] = result.pop("trace")
    return result