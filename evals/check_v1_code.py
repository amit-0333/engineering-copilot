"""Compare the graph with the V1 eval pipeline as the code is today."""
import json
import sys
from evals.check_parity import EVAL_DIR, cache_only
from evals.run_evals import run_pipeline
from src.agent.graph import run_graph
from src.config import TOP_K


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    runs = json.loads((EVAL_DIR / "results.json").read_text(encoding="utf-8"))
    records = [r for run in runs if run["name"].startswith("Final") for r in run["records"]]
    same = 0
    for r in records:
        hits, old, _, _ = run_pipeline(r["question"], TOP_K)
        new = run_graph(r["question"], llm=cache_only)
        match = (new["answer"] == old["text"]
                 and [s["url"] for s in new["sources"]] == [h["url"] for h in hits])
        same += match
        if not match:
            print(f"id {r['id']}: different")
    print(f"Graph matches V1 code: {same}/{len(records)}")


if __name__ == "__main__":
    main()