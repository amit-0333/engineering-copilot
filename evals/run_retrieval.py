import argparse
import json
import sys
import time
from dataclasses import asdict, replace
from statistics import mean, median
from src.config import ROOT
from src.retrieval.retriever import RetrievalConfig, retrieve, index_ready

EVAL_DIR = ROOT / "evals"
KS = (1, 3, 5, 10)
MINILM = "sentence-transformers/all-MiniLM-L6-v2"
BGE_BASE = "BAAI/bge-base-en-v1.5"
BASE = RetrievalConfig()

EXPERIMENTS = {
    "baseline": ("Baseline (vector, 500 tokens, bge-small)", BASE),
    "chunk300": ("Chunk size 300", replace(BASE, chunk_tokens=300)),
    "chunk800": ("Chunk size 800", replace(BASE, chunk_tokens=800)),
    "fixed500": ("Fixed-size chunks 500 (no heading awareness)", replace(BASE, chunking="fixed")),
    "minilm": ("Embedding all-MiniLM-L6-v2", replace(BASE, embedding_model=MINILM)),
    "bgebase": ("Embedding bge-base-en-v1.5", replace(BASE, embedding_model=BGE_BASE)),
    "bm25": ("BM25 only", replace(BASE, mode="bm25")),
    "hybrid": ("Hybrid (vector + BM25)", replace(BASE, mode="hybrid")),
    "hybrid_rerank": ("Hybrid + reranker", replace(BASE, mode="hybrid", reranker=True)),
    "docs_only": ("Vector, docs only filter", replace(BASE, source_filter="docs")),
}


def first_rank(hits, truth):
    for i, h in enumerate(hits, start=1):
        if h["url"] in truth:
            return i
    return None


def metrics(rows):
    out = {"n": len(rows)}
    for k in KS:
        out[f"hit@{k}"] = round(mean(1.0 if r["rank"] and r["rank"] <= k else 0.0 for r in rows), 3)
    out["mrr"] = round(mean(1.0 / r["rank"] if r["rank"] else 0.0 for r in rows), 3)
    return out


def evaluate_config(cfg, questions):
    docs_rows, disc_rows, times = [], [], []
    for q in questions:
        cat = q["category"]
        docs_truth = {u for u in q["ground_truth_sources"] if "fastapi.tiangolo.com" in u}
        if cat in ("docs-fact", "discussion-docs-link") and docs_truth:
            truth, rows = docs_truth, docs_rows
        elif cat == "discussion-only":
            truth, rows = set(q["ground_truth_sources"]), disc_rows
        else:
            continue
        start = time.time()
        hits = retrieve(q["question"], cfg, max(KS))
        times.append(time.time() - start)
        rows.append({"id": q["id"], "category": cat, "rank": first_rank(hits, truth)})
    return {"config": asdict(cfg),
             "docs": metrics(docs_rows),
            "disc": metrics(disc_rows),
            "fact": metrics([r for r in docs_rows if r["category"] == "docs-fact"]),
            "median_ms": round(median(times) * 1000), "rows": docs_rows + disc_rows}


def write_markdown(results):
    lines = [
        "# Retrieval Experiments", "",
        "Retrieval only, no LLM. Dev split. Fact = docs-fact questions (clean docs ground truth).",
        "Docs group = fact plus discussion questions that link a docs page (harsh, finding the discussion counts as a miss).",
        "Disc = discussion-only questions (leaky, reference only).", "",
        "| Experiment | Fact Hit@1 | Fact Hit@5 | Fact MRR | Docs Hit@5 | Docs MRR | Disc Hit@5 | Median ms |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key, (name, _) in EXPERIMENTS.items():
        if key not in results:
            continue
        r = results[key]
        f, d, s = r["fact"], r["docs"], r["disc"]
        lines.append(f"| {name} | {f['hit@1']:.1%} | {f['hit@5']:.1%} | {f['mrr']} | "
                     f"{d['hit@5']:.1%} | {d['mrr']} | {s['hit@5']:.1%} | {r['median_ms']} |")
    (EVAL_DIR / "retrieval_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--exp", nargs="*", default=list(EXPERIMENTS))
    args = parser.parse_args()

    questions = [q for q in json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))
                 if q["split"] == "dev"]
    path = EVAL_DIR / "retrieval_results.json"
    results = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    for key in args.exp:
        name, cfg = EXPERIMENTS[key]
        if not index_ready(cfg):
            print(f"SKIP {key}: index not built yet, see build_index commands")
            continue
        print(f"Running {key}: {name}")
        res = evaluate_config(cfg, questions)
        results[key] = res
        d = res["docs"]
        print(f"  docs n={d['n']} hit@1={d['hit@1']} hit@5={d['hit@5']} hit@10={d['hit@10']} mrr={d['mrr']} "
              f"| disc hit@5={res['disc']['hit@5']} | {res['median_ms']} ms median")
        f = res["fact"]
        print(f"  docs-fact only n={f['n']} hit@1={f['hit@1']} hit@5={f['hit@5']} mrr={f['mrr']}")
        misses = [r["id"] for r in res["rows"] if r["category"] != "discussion-only"
                  and (r["rank"] is None or r["rank"] > 5)]
        print(f"  docs questions not in top 5 (ids): {misses}")
        path.write_text(json.dumps(results, indent=2), encoding="utf-8")
        write_markdown(results)
    print("Saved to evals/retrieval_results.md")


if __name__ == "__main__":
    main()