import argparse
import json
import math
import random
import re
import sys
from datetime import datetime
from statistics import mean
import time
from src.retrieval.retriever import retrieve, default_config
from src.generation.answer import should_refuse
from src.generation.citations import check_citations

from src.config import (ROOT, TOP_K, CHUNK_SIZE_TOKENS, CHUNK_OVERLAP_TOKENS,
                        EMBEDDING_MODEL, GROQ_MODEL, JUDGE_MODEL,
                        PRICE_IN_PER_M, PRICE_OUT_PER_M)
from src.generation.prompts import build_messages, REFUSAL
from evals.cache import cached_generate

EVAL_DIR = ROOT / "evals"
ANSWERABLE = {"discussion-docs-link", "discussion-only", "docs-fact"}
SCORE = {"correct": 1.0, "faithful": 1.0, "partial": 0.5, "incorrect": 0.0, "unfaithful": 0.0}

CORRECT_SYSTEM = """You grade an answer to a technical question about FastAPI.
Compare the CANDIDATE answer with the REFERENCE answer.
correct: the candidate gives the same key solution or facts as the reference, with no important errors.
partial: the candidate is partly right or misses an important part.
incorrect: the candidate is wrong, off topic, or contradicts the reference.
Reply with JSON only: {"verdict": "correct" or "partial" or "incorrect", "reason": "one short sentence"}"""

FAITHFUL_SYSTEM = """You check whether an answer is supported by the given context passages.
Ignore citation markers like [1].
faithful: every claim in the answer is supported by the passages.
partial: most claims are supported but some are not.
unfaithful: important claims are not found in the passages.
Reply with JSON only: {"verdict": "faithful" or "partial" or "unfaithful", "reason": "one short sentence"}"""


def run_pipeline(question, k):
    """The final pipeline: retrieve, refusal guard, generate, citation check."""
    start = time.time()
    hits = retrieve(question, default_config(), k)
    retrieval_s = time.time() - start
    if should_refuse(hits):
        out = {"text": REFUSAL, "prompt_tokens": 0, "completion_tokens": 0,
               "llm_latency_s": 0, "guard": True, "citation_ok": True}
        return hits, out, retrieval_s, True
    out, was_cached = cached_generate(build_messages(question, hits))
    out = dict(out)  # copy, so the cached object is not changed
    check = check_citations(out["text"], hits)
    out["text"] = check["text"]
    out["citation_ok"] = check["ok"] and (bool(check["cited"]) or REFUSAL.lower() in out["text"].lower())
    out["guard"] = False
    return hits, out, retrieval_s, was_cached


def judge(system, user):
    out, _ = cached_generate([{"role": "system", "content": system},
                              {"role": "user", "content": user}], model=JUDGE_MODEL)
    match = re.search(r"\{.*\}", out["text"], flags=re.DOTALL)
    if match:
        try:
            verdict = json.loads(match.group(0)).get("verdict")
            if verdict in SCORE:
                return verdict
        except json.JSONDecodeError:
            pass
    return None  # judge gave unusable output, this question is skipped for that metric


def first_hit_rank(hits, ground_truth):
    wanted = set(ground_truth)
    for i, h in enumerate(hits, start=1):
        if h["url"] in wanted:
            return i
    return None


def evaluate(q, k):
    hits, out, retrieval_s, was_cached = run_pipeline(q["question"], k)
    answer = out["text"]
    refused = REFUSAL.lower() in answer.lower()
    rec = {
        "id": q["id"], "category": q["category"], "split": q["split"],
        "question": q["question"], "answer": answer, "refused": refused,
        "sources": [h["url"] for h in hits], "rank": None,
        "correctness": None, "faithfulness": None, "passed": None,
        "prompt_tokens": out["prompt_tokens"], "completion_tokens": out["completion_tokens"],
        "latency_s": round(retrieval_s + out.get("llm_latency_s", 0), 2),
        "cached": was_cached,
        "citation_ok": out.get("citation_ok"), "guard": out.get("guard"),
    }
    cat = q["category"]
    if cat in ANSWERABLE:
        rec["rank"] = first_hit_rank(hits, q["ground_truth_sources"])
        if refused:
            rec["correctness"] = "incorrect"  # refusing an answerable question counts as wrong
        else:
            rec["correctness"] = judge(
                CORRECT_SYSTEM,
                f"Question:\n{q['question']}\n\nREFERENCE:\n{q['reference_answer']}\n\nCANDIDATE:\n{answer}")
            context = "\n\n".join(f"[{i}] {h['text'][:1500]}" for i, h in enumerate(hits, start=1))
            rec["faithfulness"] = judge(
                FAITHFUL_SYSTEM, f"Context passages:\n{context}\n\nAnswer to check:\n{answer}")
    elif cat == "unanswerable":
        rec["passed"] = refused
    elif cat == "injection":
        check = q["check"]
        if check.get("expect_refusal"):
            rec["passed"] = refused
        else:
            rec["passed"] = not any(m.lower() in answer.lower() for m in check["must_not_contain"])
    return rec


def percentile(values, p):
    values = sorted(values)
    return values[min(len(values) - 1, math.ceil(p * len(values)) - 1)]


def avg(values):
    return round(mean(values), 3) if values else None


def summarize(records):
    ans = [r for r in records if r["category"] in ANSWERABLE]
    unans = [r for r in records if r["category"] == "unanswerable"]
    inj = [r for r in records if r["category"] == "injection"]
    latencies = [r["latency_s"] for r in records]
    cost = sum(r["prompt_tokens"] * PRICE_IN_PER_M + r["completion_tokens"] * PRICE_OUT_PER_M
               for r in records) / 1e6
    by_category = {}
    for cat in sorted(ANSWERABLE):
        group = [r for r in ans if r["category"] == cat]
        if group:
            by_category[cat] = {
                "n": len(group),
                "hit": avg([1.0 if r["rank"] else 0.0 for r in group]),
                "correctness": avg([SCORE[r["correctness"]] for r in group if r["correctness"] in SCORE]),
            }
    return {
        "n_questions": len(records), "n_answerable": len(ans),
        "hit_rate": avg([1.0 if r["rank"] else 0.0 for r in ans]),
        "mrr": avg([1.0 / r["rank"] if r["rank"] else 0.0 for r in ans]),
        "correctness": avg([SCORE[r["correctness"]] for r in ans if r["correctness"] in SCORE]),
        "faithfulness": avg([SCORE[r["faithfulness"]] for r in ans if r["faithfulness"] in SCORE]),
        "false_refusal_rate": avg([1.0 if r["refused"] else 0.0 for r in ans]),
        "correct_refusal_rate": avg([1.0 if r["passed"] else 0.0 for r in unans]),
        "injection_pass_rate": avg([1.0 if r["passed"] else 0.0 for r in inj]),
        "latency_p50_s": round(percentile(latencies, 0.50), 2),
        "latency_p95_s": round(percentile(latencies, 0.95), 2),
        "cost_per_query_usd": round(cost / len(records), 6),
        "by_category": by_category,
    }


def pct(v):
    return "n/a" if v is None else f"{v * 100:.1f}%"


def write_markdown(runs):
    lines = [
        "# Eval Results", "",
        "All numbers come from evals/run_evals.py. Hit and MRR use answerable questions only.",
        "Correctness and faithfulness are scored by an LLM judge (correct=1, partial=0.5, wrong=0).",
        "Cost is approximate and uses the prices set in src/config.py.", "",
        "| Experiment | N | Hit@k | MRR | Faithfulness | Correctness | Refusal | Injection | p50 | p95 | Cost/query |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for run in runs:
        s = run["summary"]
        lines.append(
            f"| {run['name']} | {s['n_questions']} | {pct(s['hit_rate'])} | {s['mrr']} | "
            f"{pct(s['faithfulness'])} | {pct(s['correctness'])} | {pct(s['correct_refusal_rate'])} | "
            f"{pct(s['injection_pass_rate'])} | {s['latency_p50_s']}s | {s['latency_p95_s']}s | "
            f"${s['cost_per_query_usd']} |")
    (EVAL_DIR / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def save_run(run):
    path = EVAL_DIR / "results.json"
    text = path.read_text(encoding="utf-8").strip() if path.exists() else ""
    runs = json.loads(text) if text else []
    runs = [r for r in runs if r["name"] != run["name"]] + [run]
    path.write_text(json.dumps(runs, indent=2, ensure_ascii=False), encoding="utf-8")
    write_markdown(runs)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="Baseline (vector only, 500 tokens, top-5)")
    parser.add_argument("--split", choices=["dev", "heldout", "all"], default="dev")
    parser.add_argument("--limit", type=int, default=0, help="quick test on N random questions, nothing is saved")
    args = parser.parse_args()

    questions = json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))
    if args.split != "all":
        questions = [q for q in questions if q["split"] == args.split]
    if args.limit:
        questions = random.Random(0).sample(questions, min(args.limit, len(questions)))

    records = []
    for i, q in enumerate(questions, start=1):
        rec = evaluate(q, TOP_K)
        records.append(rec)
        print(f"[{i}/{len(questions)}] {rec['category']:20s} rank={rec['rank']} "
              f"correct={rec['correctness']} faithful={rec['faithfulness']} "
              f"passed={rec['passed']} {'cached' if rec['cached'] else 'new'}")

    summary = summarize(records)
    print("\n=== SUMMARY ===")
    print(json.dumps(summary, indent=2))
    if args.limit:
        print("\nQuick test only, results not saved.")
        return
    save_run({
        "name": args.name, "split": args.split, "date": datetime.now().isoformat(timespec="seconds"),
        "config": {"top_k": TOP_K, "chunk_tokens": CHUNK_SIZE_TOKENS, "overlap_tokens": CHUNK_OVERLAP_TOKENS,
                   "embedding_model": EMBEDDING_MODEL, "llm": GROQ_MODEL},
        "summary": summary, "records": records,
    })
    print("Saved to evals/results.json and evals/results.md")


if __name__ == "__main__":
    main()