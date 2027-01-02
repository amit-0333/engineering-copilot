"""The data tool: a governed metric first, model written SQL only if none matches.

Usage: python -m src.analytics.tool "question" """
import sys
from src.analytics.db import connect_readonly
from src.analytics.matcher import component_names, match
from src.analytics.metrics import run_metric
from src.analytics.text_to_sql import SqlResult, answer_with_sql


def ask_data(con, question, llm=None):
    """Return (source, SqlResult). source is "metric:<name>" or "llm"."""
    found = match(question, component_names(con))
    if found:
        metric = run_metric(con, *found)
        used = metric.params
        note = (f"{metric.description} Period: {used['start']:%Y-%m-%d} to before {used['end']:%Y-%m-%d}. "
                f"Component: {used['component']}. Type: {used['issue_type']}.")
        return f"metric:{metric.metric}", SqlResult(question=question, status="ok", sql=metric.sql,
                                                    columns=metric.columns, rows=metric.rows, message=note)
    return "llm", answer_with_sql(con, question, llm)


def show(source, result):
    print(f"\nQ: {result.question}")
    print(f"  source: {source}, status: {result.status}, attempts: {result.attempts}, "
          f"tokens: {result.prompt_tokens} in {result.completion_tokens} out")
    if result.message:
        print(f"  note: {result.message}")
    if source == "llm" and result.sql:
        print(f"  sql: {result.sql}")
    if result.status == "ok":
        print("  " + " | ".join(result.columns))
        for row in result.rows[:10]:
            print("  " + " | ".join(str(v)[:80] for v in row))
        print(f"  ({len(result.rows)} rows{', cut off at the limit' if result.truncated else ''})")


SAMPLES = [
    "How many open issues have more than 20 comments?",
    "What percentage of Groupby issues are still open?",
    "Which 5 components have the most regressions?",
    "Who closed the most issues?",
    "How many issues did first time contributors open in 2025?",
    "Delete all issues labelled Stale.",
]


def main():
    con = connect_readonly()
    for question in sys.argv[1:] or SAMPLES:
        show(*ask_data(con, question))


if __name__ == "__main__":
    main()