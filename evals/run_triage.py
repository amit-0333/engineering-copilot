"""Duplicate detection baseline with embeddings only. No LLM."""
import json
import sys
from src.config import ROOT
from src.triage.similar import load_issues, load_vectors, find_similar

EVAL_DIR = ROOT / "evals"
THRESHOLDS = [0.70, 0.725, 0.75, 0.775, 0.80, 0.825, 0.85, 0.875, 0.90, 0.925]


def score_at(rows, threshold):
    """A flag counts as correct only if it points at the true original."""
    flagged = [r for r in rows if r["score"] >= threshold]
    correct = sum(r["positive"] and r["hit"] for r in flagged)
    positives = sum(r["positive"] for r in rows)
    precision = correct / len(flagged) if flagged else 0.0
    recall = correct / positives if positives else 0.0
    f1 = 2 * precision * recall / (precision + recall) if correct else 0.0
    return precision, recall, f1


def build_rows(split):
    pairs = json.loads((EVAL_DIR / "triage_pairs.json").read_text(encoding="utf-8"))
    issues = load_issues()
    numbers, vectors = load_vectors(issues)
    index = {n: i for i, n in enumerate(numbers)}
    # Issues used as queries are never search results
    queries = {p["query"] for p in pairs["positives"] + pairs["negatives"]}
    rows = []
    for item in pairs["positives"] + pairs["negatives"]:
        if item["split"] != split:
            continue
        q = item["query"]
        found = find_similar(vectors[index[q]], numbers, vectors, issues,
                             before=issues[q]["created"], skip=queries)
        top = [n for n, _ in found]
        original = item.get("original")
        rows.append({"query": q, "original": original, "top": top,
                     "positive": original is not None, "score": found[0][1] if found else 0.0,
                     "hit": bool(top) and top[0] == original,
                     "rank": top.index(original) + 1 if original in top else None})
    return rows


def main():
    split = sys.argv[1] if len(sys.argv) > 1 else "dev"
    rows = build_rows(split)
    positives = [r for r in rows if r["positive"]]
    lines = ["# Duplicate detection, embeddings only", "",
             f"Split: {split}. Duplicates: {len(positives)}. Non duplicates: {len(rows) - len(positives)}.", ""]
    for k in [1, 5, 10]:
        found = sum(1 for r in positives if r["rank"] and r["rank"] <= k)
        lines.append(f"Original in top {k}: {found}/{len(positives)} ({found / len(positives):.1%})")
    lines += ["", "| Threshold | Precision | Recall | F1 |", "|---|---|---|---|"]
    for t in THRESHOLDS:
        p, r, f1 = score_at(rows, t)
        lines.append(f"| {t} | {p:.1%} | {r:.1%} | {f1:.3f} |")
    report = "\n".join(lines) + "\n"
    (EVAL_DIR / f"triage_results_{split}.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()