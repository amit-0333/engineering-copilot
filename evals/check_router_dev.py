"""List dev questions the router sends somewhere other than docs."""
import json
import sys
from src.agent.router import classify
from src.config import ROOT
from evals.cache import cached_generate


def cached_llm(messages):
    return cached_generate(messages)[0]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    rows = json.loads((ROOT / "evals" / "questions.json").read_text(encoding="utf-8"))
    for q in [r for r in rows if r["split"] == "dev"]:
        decision, _, _ = classify(q["question"], cached_llm)
        if decision.route != "docs_question":
            title = q["question"].splitlines()[0][:80]
            print(f"{q['id']} | {q['category']} | {decision.route} | {title}")


if __name__ == "__main__":
    main()