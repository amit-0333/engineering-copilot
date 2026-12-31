"""Duplicate detection with an LLM check on the top candidates."""
import random
import sys
from src.config import ROOT
from src.triage.decide import decide, CANDIDATES
from src.triage.similar import load_issues
from evals.cache import cached_generate
from evals.run_triage import build_rows, score_at

EVAL_DIR = ROOT / "evals"
BASELINE_THRESHOLD = 0.80  # best F1 on the full dev split


def cached_llm(messages):
    return cached_generate(messages)[0]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    split = sys.argv[1] if len(sys.argv) > 1 else "dev"
    rows = build_rows(split)
    issues = load_issues()
    rng = random.Random(0)
    sample = (rng.sample([r for r in rows if r["positive"]], 60)
              + rng.sample([r for r in rows if not r["positive"]], 40))

    judged = []
    tokens = unparsed = 0
    for i, r in enumerate(sample, start=1):
        top = r["top"][:CANDIDATES]
        position, parsed, used = decide(issues[r["query"]], [issues[n] for n in top], cached_llm)
        tokens += used
        unparsed += not parsed
        predicted = top[position] if position is not None else None
        judged.append({"positive": r["positive"], "score": 1.0 if predicted else 0.0,
                       "hit": predicted is not None and predicted == r["original"]})
        print(f"[{i}/{len(sample)}] issue {r['query']} predicted={predicted}")

    in_top = sum(1 for r in sample if r["positive"] and r["rank"] and r["rank"] <= CANDIDATES)
    lines = ["# Duplicate detection with LLM check", "",
             f"Split: {split}. Sample: 60 duplicates, 40 non duplicates.",
             f"Original in top {CANDIDATES}: {in_top}/60 (the recall ceiling)",
             f"Unparsed replies: {unparsed}. Total tokens: {tokens}.", "",
             "| Method | Precision | Recall | F1 |", "|---|---|---|---|"]
    for name, data, t in [(f"Embeddings, threshold {BASELINE_THRESHOLD}", sample, BASELINE_THRESHOLD),
                          ("Embeddings plus LLM check", judged, 0.5)]:
        p, rec, f1 = score_at(data, t)
        lines.append(f"| {name} | {p:.1%} | {rec:.1%} | {f1:.3f} |")
    report = "\n".join(lines) + "\n"
    (EVAL_DIR / f"triage_llm_results_{split}.md").write_text(report, encoding="utf-8")
    print("\n" + report)


if __name__ == "__main__":
    main()