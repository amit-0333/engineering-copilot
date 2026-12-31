from src.triage.suggest import suggest_labels


def test_closer_issues_count_more_and_status_labels_are_ignored():
    issues = {1: {"labels": ["Bug", "Needs Triage"]}, 2: {"labels": ["Docs"]}, 3: {"labels": ["Docs"]}}
    found = [(1, 0.9), (2, 0.5), (3, 0.3)]
    assert suggest_labels(found, issues) == ["Bug", "Docs"]