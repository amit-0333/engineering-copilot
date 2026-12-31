import numpy as np
from evals.run_triage import score_at
from src.triage.similar import find_similar


def test_wrong_original_does_not_count():
    rows = [{"positive": True, "hit": True, "score": 0.9},
            {"positive": True, "hit": False, "score": 0.9},
            {"positive": False, "hit": False, "score": 0.5}]
    precision, recall, _ = score_at(rows, 0.8)
    assert precision == 0.5 and recall == 0.5


def test_search_returns_only_older_issues():
    issues = {1: {"created": "2020"}, 2: {"created": "2022"}}
    vectors = np.array([[1.0, 0.0], [1.0, 0.0]])
    found = find_similar(np.array([1.0, 0.0]), [1, 2], vectors, issues, before="2021")
    assert [n for n, _ in found] == [1]