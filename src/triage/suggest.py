"""Triage one new issue: duplicate check, labels and related issues."""
from src.retrieval.embeddings import get_model
from src.triage.collect import clean
from src.triage.decide import decide, CANDIDATES
from src.triage.similar import load_issues, load_vectors, find_similar

# These labels describe workflow status, not the content of an issue
STATUS_LABELS = {"Needs Triage", "Needs Info", "Needs Discussion", "Closing Candidate"}


def suggest_labels(found, issues, n=3):
    """Similar issues vote for their labels. Closer issues count more."""
    votes = {}
    for number, score in found:
        for label in issues[number]["labels"]:
            if label not in STATUS_LABELS:
                votes[label] = votes.get(label, 0.0) + score
    return sorted(votes, key=lambda label: -votes[label])[:n]


def triage(title, body, llm=None):
    issues = load_issues()
    numbers, vectors = load_vectors(issues)
    new = {"title": title, "text": clean(body)}
    vector = get_model().encode(f"{new['title']}\n{new['text']}", normalize_embeddings=True)
    found = find_similar(vector, numbers, vectors, issues)
    top = [number for number, _ in found[:CANDIDATES]]
    position, _, tokens = decide(new, [issues[number] for number in top], llm)
    return {"duplicate_of": top[position] if position is not None else None,
            "labels": suggest_labels(found, issues),
            "related": [{"number": n, "title": issues[n]["title"], "score": round(s, 3)}
                        for n, s in found[:CANDIDATES]],
            "tokens": tokens}