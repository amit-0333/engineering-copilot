"""Embed issues once and search them by similarity."""
import json
import numpy as np
from src.config import PROCESSED_DIR
from src.retrieval.embeddings import get_model

ISSUES_FILE = PROCESSED_DIR / "triage_issues.json"
VECTORS_FILE = PROCESSED_DIR / "triage_vectors.npz"


def load_issues():
    if not ISSUES_FILE.exists():
        raise SystemExit("Run: python -m src.triage.collect")
    raw = json.loads(ISSUES_FILE.read_text(encoding="utf-8"))
    return {int(number): issue for number, issue in raw.items()}


def issue_text(issue):
    return f"{issue['title']}\n{issue['text']}"


def load_vectors(issues):
    numbers = sorted(issues)
    if VECTORS_FILE.exists():
        saved = np.load(VECTORS_FILE)
        if saved["numbers"].tolist() == numbers:
            return numbers, saved["vectors"]
    print(f"Embedding {len(numbers)} issues, this happens once")
    vectors = get_model().encode([issue_text(issues[n]) for n in numbers], batch_size=8,
                                 normalize_embeddings=True, show_progress_bar=True)
    np.savez(VECTORS_FILE, numbers=np.array(numbers), vectors=vectors)
    return numbers, vectors


def find_similar(vector, numbers, vectors, issues, before=None, skip=(), k=10):
    """Return (number, score) pairs, best first. before keeps only older issues."""
    scores = vectors @ vector
    found = []
    for i in np.argsort(-scores):
        number = numbers[i]
        if number in skip or (before and issues[number]["created"] >= before):
            continue
        found.append((number, float(scores[i])))
        if len(found) == k:
            break
    return found