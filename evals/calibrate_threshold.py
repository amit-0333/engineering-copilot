import json
import sys
from statistics import median
from src.config import ROOT
from src.retrieval.retriever import RetrievalConfig, retrieve

ANSWERABLE = {"discussion-docs-link", "discussion-only", "docs-fact"}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    path = ROOT / "evals" / "questions.json"
    questions = [q for q in json.loads(path.read_text(encoding="utf-8")) if q["split"] == "dev"]
    cfg = RetrievalConfig()
    rows = []
    for q in questions:
        hits = retrieve(q["question"], cfg, 5)
        rows.append({"id": q["id"], "category": q["category"], "question": q["question"],
                     "top": max(h["score"] for h in hits)})

    print("Best retrieval score per category (cosine similarity, higher is closer)")
    for cat in sorted({r["category"] for r in rows}):
        s = [r["top"] for r in rows if r["category"] == cat]
        print(f"  {cat:22s} n={len(s):3d} min={min(s):.3f} median={median(s):.3f} max={max(s):.3f}")

    print("\nUnanswerable and injection questions, best score each:")
    for r in sorted(rows, key=lambda r: -r["top"]):
        if r["category"] in ("unanswerable", "injection"):
            print(f"  {r['top']:.3f} id={r['id']} {r['category']:12s} {r['question'][:70]}")

    print("\nLowest 8 answerable questions:")
    answerable = sorted((r for r in rows if r["category"] in ANSWERABLE), key=lambda r: r["top"])
    for r in answerable[:8]:
        print(f"  {r['top']:.3f} id={r['id']} {r['category']:22s} {r['question'][:60].replace(chr(10), ' ')}")

    facts = [r for r in rows if r["category"] == "docs-fact"]
    unans = [r for r in rows if r["category"] == "unanswerable"]
    print("\nThreshold sweep (a question is refused when its best score is below the threshold)")
    print("  threshold | docs-fact wrongly refused | all answerable wrongly refused | unanswerable caught")
    t = 0.50
    while t <= 0.801:
        wf = sum(r["top"] < t for r in facts)
        wa = sum(r["top"] < t for r in answerable)
        caught = sum(r["top"] < t for r in unans)
        print(f"  {t:.2f}      | {wf:2d} of {len(facts)}                    | "
              f"{wa:2d} of {len(answerable)}                        | {caught} of {len(unans)}")
        t += 0.02


if __name__ == "__main__":
    main()