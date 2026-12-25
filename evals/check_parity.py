"""Check that the graph reproduces the saved V1 Final runs. Uses no LLM tokens."""
import hashlib
import json
import sys
from src.agent.graph import run_graph
from src.config import ROOT, GROQ_MODEL, LLM_TEMPERATURE
from evals.cache import _load

EVAL_DIR = ROOT / "evals"


def cache_only(messages):
    """Return the saved V1 reply for this exact prompt. Never calls the model."""
    raw = json.dumps([GROQ_MODEL, LLM_TEMPERATURE, messages], sort_keys=True)
    hit = _load().get(hashlib.sha256(raw.encode()).hexdigest())
    if hit is None:
        raise KeyError("prompt not in cache")
    return hit


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    runs = json.loads((EVAL_DIR / "results.json").read_text(encoding="utf-8"))
    records = [r for run in runs if run["name"].startswith("Final") for r in run["records"]]
    sources_ok = guard_ok = answer_ok = compared = missing = 0
    for r in records:
        try:
            out = run_graph(r["question"], llm=cache_only)
        except KeyError:
            missing += 1
            print(f"id {r['id']}: prompt not in cache")
            continue
        same_sources = [s["url"] for s in out["sources"]] == r["sources"]
        same_guard = out["refused_by_guard"] == r["guard"]
        same_answer = out["answer"] == r["answer"]
        compared += 1
        sources_ok += same_sources
        guard_ok += same_guard
        answer_ok += same_answer
        if not (same_sources and same_guard and same_answer):
            print(f"id {r['id']}: sources={same_sources} guard={same_guard} answer={same_answer}")
    print(f"\nRecords: {len(records)}  compared: {compared}  not in cache: {missing}")
    print(f"Same sources: {sources_ok}/{compared}")
    print(f"Same guard decision: {guard_ok}/{compared}")
    print(f"Same answer: {answer_ok}/{compared}")


if __name__ == "__main__":
    main()