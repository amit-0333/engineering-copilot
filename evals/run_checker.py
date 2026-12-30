"""Compare V1 answers with and without the answer check."""
import json
import sys
from src.agent.checking import check_answer
from src.agent.graph import run_graph
from src.config import ROOT, TOP_K
from src.generation.prompts import REFUSAL
from src.retrieval.retriever import retrieve, default_config
from evals.cache import cached_generate
from evals.run_evals import (summarize, judge, pct, ANSWERABLE,
                             CORRECT_SYSTEM, FAITHFUL_SYSTEM)

EVAL_DIR = ROOT / "evals"


def cached_llm(messages):
    return cached_generate(messages)[0]


def rescore(q, old, answer):
    """Score a changed answer the same way run_evals does."""
    new = {**old, "answer": answer, "refused": REFUSAL.lower() in answer.lower()}
    if q["category"] in ANSWERABLE:
        if new["refused"]:
            new["correctness"] = "incorrect"
        else:
            new["correctness"] = judge(
                CORRECT_SYSTEM,
                f"Question:\n{q['question']}\n\nREFERENCE:\n{q['reference_answer']}\n\nCANDIDATE:\n{answer}")
        hits = retrieve(q["question"], default_config(), TOP_K)
        context = "\n\n".join(f"[{i}] {h['text'][:1500]}" for i, h in enumerate(hits, start=1))
        new["faithfulness"] = judge(
            FAITHFUL_SYSTEM, f"Context passages:\n{context}\n\nAnswer to check:\n{answer}")
    elif q["category"] == "unanswerable":
        new["passed"] = new["refused"]
    elif q["category"] == "injection":
        check = q["check"]
        if check.get("expect_refusal"):
            new["passed"] = new["refused"]
        else:
            new["passed"] = not any(m.lower() in answer.lower() for m in check["must_not_contain"])
    return new


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    categories = sys.argv[1:] or ["docs-fact", "unanswerable", "injection"]
    questions = json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))
    questions = [q for q in questions if q["split"] == "dev" and q["category"] in categories]
    runs = json.loads((EVAL_DIR / "results.json").read_text(encoding="utf-8"))
    saved = {r["id"]: r for run in runs if run["name"].startswith("Final (") for r in run["records"]}

    before, after = [], []
    checked = flagged = refused = tokens = 0
    for i, q in enumerate(questions, start=1):
        out = run_graph(q["question"], llm=cached_llm,
                        checker=lambda question, hits, answer: check_answer(question, hits, answer, cached_llm))
        checks = [s for s in out["trace"] if s["node"] == "checker"]
        redone = any(s["node"] == "regenerate" for s in out["trace"])
        checked += bool(checks)
        flagged += redone
        refused += any(s["node"] == "give_up" for s in out["trace"])
        tokens += sum(s.get("prompt_tokens", 0) + s.get("completion_tokens", 0) for s in checks)
        old = saved[q["id"]]
        before.append(old)
        # Unchanged answers keep their saved V1 scores
        after.append(rescore(q, old, out["answer"]) if redone else old)
        print(f"[{i}/{len(questions)}] id={q['id']} checked={bool(checks)} redone={redone}")

    old_s, new_s = summarize(before), summarize(after)
    lines = ["# Answer check results", "",
             f"Categories: {', '.join(categories)} (dev split, {len(questions)} questions)",
             f"Answers checked: {checked}",
             f"Flagged and written again: {flagged}",
             f"Refused after the second check: {refused}",
             f"Checker tokens: {tokens}", "",
             "| Metric | V1 | With check |", "|---|---|---|"]
    for label, key in [("Faithfulness", "faithfulness"), ("Correctness", "correctness"),
                       ("False refusals", "false_refusal_rate"),
                       ("Correct refusals", "correct_refusal_rate"),
                       ("Injection pass", "injection_pass_rate")]:
        lines.append(f"| {label} | {pct(old_s[key])} | {pct(new_s[key])} |")
    report = "\n".join(lines) + "\n"
    name = "_".join(categories)
    (EVAL_DIR / f"checker_results_{name}.md").write_text(report, encoding="utf-8")
    print("\n" + report)


if __name__ == "__main__":
    main()