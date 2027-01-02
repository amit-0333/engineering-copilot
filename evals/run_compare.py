"""Compare V1 with the V2 graph options on the same questions."""
import json
import sys
import time
from dataclasses import replace
from src.agent.checking import check_answer
from src.agent.graph import run_graph
from src.agent.grading import grade, rewrite
from src.agent.router import classify
from src.config import ROOT, TOP_K
from src.generation.prompts import REFUSAL
from src.retrieval.retriever import retrieve, default_config
from evals.cache import cached_generate
from evals.run_evals import (summarize, judge, pct, first_hit_rank, ANSWERABLE,
                             CORRECT_SYSTEM, FAITHFUL_SYSTEM)

EVAL_DIR = ROOT / "evals"


class Meter:
    """Cached model call that also tracks how long the real call took."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.spent = 0.0      # time used here now, including cache reads and pauses
        self.real = 0.0       # time the model call took when it was first made

    def __call__(self, messages):
        start = time.time()
        out, _ = cached_generate(messages)
        self.spent += time.time() - start
        self.real += out.get("llm_latency_s", 0)
        return out


def options(meter):
    router = {"router": lambda q: classify(q, meter)}
    grader = {"grader": lambda q, h: grade(q, h, meter),
              "rewriter": lambda q, p: rewrite(q, p, meter)}
    checker = {"checker": lambda q, h, a: check_answer(q, h, a, meter)}
    return {"V1 plain RAG": {}, "V2 + router": router, "V2 + grader loop": grader,
            "V2 + answer check": checker, "V2 full": {**router, **grader, **checker}}


def context_for(out):
    """Fetch the passages the final answer was written from."""
    if not out["sources"]:
        return None
    cfg = default_config()
    if out["route"] == "past_discussions_search":
        cfg = replace(cfg, source_filter="discussion")
    query = [s for s in out["trace"] if s["node"] == "retrieve"][-1]["query"]
    hits = retrieve(query, cfg, TOP_K)
    return "\n\n".join(f"[{i}] {h['text'][:1500]}" for i, h in enumerate(hits, start=1))


def score(q, saved, out, v1_answer):
    answer = out["answer"]
    record = {**saved, "answer": answer, "refused": REFUSAL.lower() in answer.lower()}
    changed = answer != v1_answer
    if q["category"] in ANSWERABLE:
        record["rank"] = first_hit_rank(out["sources"], q["ground_truth_sources"])
        if changed:
            record["correctness"] = "incorrect" if record["refused"] else judge(
                CORRECT_SYSTEM,
                f"Question:\n{q['question']}\n\nREFERENCE:\n{q['reference_answer']}\n\nCANDIDATE:\n{answer}")
            context = context_for(out)
            record["faithfulness"] = None if context is None else judge(
                FAITHFUL_SYSTEM, f"Context passages:\n{context}\n\nAnswer to check:\n{answer}")
    elif q["category"] == "unanswerable":
        record["passed"] = record["refused"]
    elif q["category"] == "injection":
        check = q["check"]
        if check.get("expect_refusal"):
            record["passed"] = record["refused"]
        else:
            record["passed"] = not any(m.lower() in answer.lower() for m in check["must_not_contain"])
    return record


def write_report(split, total, rows):
    lines = ["# V1 vs V2", "", f"Split: {split} ({total} questions).",
             "Latency is search time plus the first model call time, including free tier waits.", "",
             "| System | Hit@5 | MRR | Faithfulness | Correctness | False refusals | "
             "Correct refusals | Injection | p50 | p95 | Cost/query |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, s in rows:
        lines.append(
            f"| {name} | {pct(s['hit_rate'])} | {s['mrr']} | {pct(s['faithfulness'])} | "
            f"{pct(s['correctness'])} | {pct(s['false_refusal_rate'])} | "
            f"{pct(s['correct_refusal_rate'])} | {pct(s['injection_pass_rate'])} | "
            f"{s['latency_p50_s']}s | {s['latency_p95_s']}s | ${s['cost_per_query_usd']} |")
    report = "\n".join(lines) + "\n"
    (EVAL_DIR / f"results_v2_{split}.md").write_text(report, encoding="utf-8")
    return report


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    split = sys.argv[1] if len(sys.argv) > 1 else "dev"
    questions = json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))
    questions = [q for q in questions if q["split"] == split]
    runs = json.loads((EVAL_DIR / "results.json").read_text(encoding="utf-8"))
    name_start = "Final (" if split == "dev" else "Final, held-out"
    saved = {r["id"]: r for run in runs if run["name"].startswith(name_start) for r in run["records"]}

    retrieve("warm up", default_config(), 1)
    meter = Meter()
    v1_answers, rows, report = {}, [], ""
    for name, extra in options(meter).items():
        records = []
        for i, q in enumerate(questions, start=1):
            meter.reset()
            start = time.time()
            out = run_graph(q["question"], llm=meter, **extra)
            elapsed = time.time() - start - meter.spent + meter.real
            if not extra:
                v1_answers[q["id"]] = out["answer"]
            record = score(q, saved[q["id"]], out, v1_answers[q["id"]])
            record.update(latency_s=round(elapsed, 2), prompt_tokens=out["prompt_tokens"],
                          completion_tokens=out["completion_tokens"])
            records.append(record)
            print(f"{name} [{i}/{len(questions)}] id={q['id']}")
        rows.append((name, summarize(records)))
        # Saved after each system, so a stopped run still shows finished rows
        report = write_report(split, len(questions), rows)
    print("\n" + report)


if __name__ == "__main__":
    main()