"""Measure label suggestions against the real labels. No LLM."""
import json
from collections import Counter
from src.config import ROOT
from src.triage.similar import load_issues, load_vectors, find_similar
from src.triage.suggest import suggest_labels, STATUS_LABELS

EVAL_DIR = ROOT / "evals"


def main():
    pairs = json.loads((EVAL_DIR / "triage_pairs.json").read_text(encoding="utf-8"))
    items = pairs["positives"] + pairs["negatives"]
    queries = {item["query"] for item in items}
    issues = load_issues()
    numbers, vectors = load_vectors(issues)
    index = {n: i for i, n in enumerate(numbers)}

    counts = Counter(label for n, issue in issues.items() if n not in queries
                     for label in issue["labels"] if label not in STATUS_LABELS)
    common = [label for label, _ in counts.most_common(3)]

    total = 0
    scores = {"Similar issues": [0, 0, 0], "Always the 3 most common": [0, 0, 0]}
    for item in items:
        q = item["query"]
        truth = set(issues[q]["labels"]) - STATUS_LABELS
        if item["split"] != "dev" or not truth:
            continue
        total += 1
        found = find_similar(vectors[index[q]], numbers, vectors, issues,
                             before=issues[q]["created"], skip=queries)
        for name, guess in [("Similar issues", suggest_labels(found, issues)),
                            ("Always the 3 most common", common)]:
            right = len(truth & set(guess))
            scores[name][0] += right > 0
            scores[name][1] += right / len(guess) if guess else 0
            scores[name][2] += right / len(truth)

    lines = ["# Label suggestion", "", f"Dev issues with real labels: {total}", "",
             "| Method | At least one right in 3 | Precision | Recall |", "|---|---|---|---|"]
    for name, (hit, precision, recall) in scores.items():
        lines.append(f"| {name} | {hit / total:.1%} | {precision / total:.1%} | {recall / total:.1%} |")
    report = "\n".join(lines) + "\n"
    (EVAL_DIR / "label_results_dev.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()