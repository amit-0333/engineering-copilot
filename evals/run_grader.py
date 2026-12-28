"""Measure what the grader loop does to retrieval. No answers are generated."""
import sys
import json
from src.agent.graph import run_graph
from src.agent.grading import grade, rewrite
from src.config import ROOT
from evals.cache import cached_generate
from evals.run_evals import first_hit_rank, ANSWERABLE

EVAL_DIR = ROOT / "evals"


def cached_llm(messages):
    return cached_generate(messages)[0]


def no_answer(messages):
    return {"text": "", "prompt_tokens": 0, "completion_tokens": 0}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    categories = sys.argv[1:] or ["docs-fact", "unanswerable"]
    rows = json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))
    rows = [q for q in rows if q["split"] == "dev" and q["category"] in categories]
    answerable = looped = gave_up = false_give_up = stopped = unanswerable = tokens = 0
    hit_before = hit_after = mrr_before = mrr_after = helped = hurt = 0

    for i, q in enumerate(rows, start=1):
        out = run_graph(q["question"], llm=no_answer,
                        grader=lambda question, hits: grade(question, hits, cached_llm),
                        rewriter=lambda question, previous: rewrite(question, previous, cached_llm))
        searches = [s for s in out["trace"] if s["node"] == "retrieve"]
        verdicts = [s for s in out["trace"] if s["node"] == "grader"]
        stuck = any(s["node"] == "give_up" for s in out["trace"])
        looped += len(searches) > 1
        gave_up += stuck
        tokens += out["prompt_tokens"] + out["completion_tokens"]
        if q["category"] in ANSWERABLE:
            answerable += 1
            false_give_up += stuck
            gold = [u for u in q["ground_truth_sources"] if "/discussions/" not in u]
            before = first_hit_rank([{"url": u} for u in searches[0]["urls"]], gold)
            after = first_hit_rank([{"url": u} for u in searches[-1]["urls"]], gold)
            score_before = 1 / before if before else 0
            score_after = 1 / after if after else 0
            hit_before += before is not None
            hit_after += after is not None
            mrr_before += score_before
            mrr_after += score_after
            helped += score_after > score_before
            hurt += score_after < score_before
        elif q["category"] == "unanswerable":
            unanswerable += 1
            stopped += not verdicts[-1]["relevant"]
        print(f"[{i}/{len(rows)}] id={q['id']} searches={len(searches)} gave_up={stuck}")

    lines = ["# Grader loop results", "",
             f"Categories: {', '.join(categories)} (dev split, {len(rows)} questions)",
             f"Loop triggered: {looped}/{len(rows)}",
             f"Gave up: {gave_up}/{len(rows)}",
             f"Total tokens: {tokens}"]
    if answerable:
        lines += [f"Hit@5 first search: {hit_before}/{answerable}, after loop: {hit_after}/{answerable}",
                  f"MRR first search: {mrr_before / answerable:.3f}, after loop: {mrr_after / answerable:.3f}",
                  f"Questions helped: {helped}, hurt: {hurt}",
                  f"Answerable questions wrongly given up: {false_give_up}/{answerable}"]
    if unanswerable:
        lines.append(f"Unanswerable stopped by the grader step: {stopped}/{unanswerable}")
    report = "\n".join(lines) + "\n"
    name = "_".join(categories)
    (EVAL_DIR / f"grader_results_{name}.md").write_text(report, encoding="utf-8")
    print("\n" + report)


if __name__ == "__main__":
    main()