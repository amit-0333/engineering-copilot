"""Try the metrics layer. Usage: python -m src.analytics.ask "question"
With no question it runs a list of examples."""
import sys
import time
from src.analytics.db import connect_readonly
from src.analytics.matcher import component_names, match
from src.analytics.metrics import run_metric

EXAMPLES = [
    "Which component has the slowest time to close?",
    "How long does it take to close Groupby bugs?",
    "What share of bugs were closed within 30 days in 2025?",
    "How many bug reports were opened each month this year?",
    "How many issues were closed per month in 2026?",
    "Which component has the largest backlog?",
    "Which labels are growing fastest?",
    "Who opened the most issues since 2022?",
    "What percentage of issues are duplicates?",
    "Show issues by type in the last 12 months",
    "Who answers the most discussions?",
]


def answer(con, question):
    print(f"\nQ: {question}")
    found = match(question, component_names(con))
    if not found:
        print("  no governed metric matches")
        return
    name, params = found
    start = time.time()
    result = run_metric(con, name, params)
    used = result.params
    print(f"  metric: {name} ({(time.time() - start) * 1000:.0f} ms)")
    print(f"  period: {used['start']:%Y-%m-%d} to before {used['end']:%Y-%m-%d}, "
          f"component: {used['component']}, type: {used['issue_type']}")
    print("  " + " | ".join(result.columns))
    for row in result.rows[:12]:
        print("  " + " | ".join(str(v) for v in row))


def main():
    con = connect_readonly()
    for question in sys.argv[1:] or EXAMPLES:
        answer(con, question)


if __name__ == "__main__":
    main()