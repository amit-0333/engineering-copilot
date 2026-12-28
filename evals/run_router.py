"""Measure router accuracy. Replies are cached, so a rerun costs nothing."""
import json
import sys
from src.agent.router import classify, ROUTES
from src.config import ROOT
from evals.cache import cached_generate

EVAL_DIR = ROOT / "evals"


def cached_llm(messages):
    return cached_generate(messages)[0]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    name = sys.argv[1] if len(sys.argv) > 1 else "router_questions"
    rows = json.loads((EVAL_DIR / f"{name}.json").read_text(encoding="utf-8"))
    table = {a: {b: 0 for b in ROUTES} for a in ROUTES}
    clear = clear_ok = unsure = unsure_ok = unparsed = tokens = 0
    errors = []
    for row in rows:
        decision, tokens_in, tokens_out = classify(row["question"], cached_llm)
        tokens += tokens_in + tokens_out
        unparsed += decision.reason == "unparsed"
        ok = decision.route in row["accept"]
        if row.get("ambiguous"):
            unsure += 1
            unsure_ok += ok
        else:
            clear += 1
            clear_ok += ok
            table[row["accept"][0]][decision.route] += 1
        if not ok:
            expected = " or ".join(row["accept"])
            errors.append(f"- {row['question']} (expected {expected}, got {decision.route})")

    lines = ["# Router results", "",
             f"Question file: {name}",
             f"Clear questions: {clear_ok}/{clear} ({clear_ok / clear:.1%})",
             f"Ambiguous questions with an acceptable route: {unsure_ok}/{unsure}",
             f"Unparsed replies: {unparsed}",
             f"Average tokens per routing call: {tokens / len(rows):.0f}", "",
             "Confusion table for clear questions. Rows are expected, columns are predicted.", "",
             "| | " + " | ".join(ROUTES) + " |", "|---|" + "---|" * len(ROUTES)]
    for expected in ROUTES:
        lines.append(f"| {expected} | " + " | ".join(str(table[expected][p]) for p in ROUTES) + " |")
    lines += ["", "Errors:"] + (errors or ["- none"])
    report = "\n".join(lines) + "\n"
    out_name = "router_results.md" if name == "router_questions" else f"{name}_results.md"
    (EVAL_DIR / out_name).write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()