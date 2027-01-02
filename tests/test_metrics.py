"""Every expected number here was worked out by hand from the small data set below."""
from datetime import datetime
import pytest
from src.analytics import metrics
from src.analytics.ask import EXAMPLES
from src.analytics.build_db import build
from src.analytics.db import connect_readonly
from src.analytics.matcher import match
from src.analytics.metrics import METRICS, MetricParams, run_metric
from tests.test_analytics_db import issue

COMPONENTS = ["Groupby", "IO CSV", "Window", "Missing-data"]


@pytest.fixture
def con(tmp_path, monkeypatch):
    monkeypatch.setattr(metrics, "MIN_CLOSED", 1)
    nodes = [
        # closed after 2 days
        issue(1, "2025-03-01T00:00:00Z", "2025-03-03T00:00:00Z", ["Bug", "Groupby"], "amy"),
        # closed after 40 days
        issue(2, "2026-03-01T00:00:00Z", "2026-04-10T00:00:00Z", ["Bug", "Groupby"], "amy"),
        # still open
        issue(3, "2026-03-15T00:00:00Z", None, ["Bug", "IO CSV"], "bob"),
        # closed after 10 days, duplicate
        issue(4, "2026-05-01T00:00:00Z", "2026-05-11T00:00:00Z",
              ["Enhancement", "IO CSV", "Duplicate Report"], "amy"),
        # opened less than 30 days before the snapshot
        issue(5, "2026-12-20T00:00:00Z", None, ["Bug", "Groupby"], None),
    ]
    page = {"fetched_at": "x", "cursor": "x", "has_next": False, "nodes": nodes}
    build([page], tmp_path / "m.duckdb")
    connection = connect_readonly(tmp_path / "m.duckdb")
    yield connection
    connection.close()


def rows(con, name, **params):
    return run_metric(con, name, MetricParams(**params)).rows


def test_time_to_close(con):
    # closed issues took 2, 40 and 10 days: median 10, mean 17.3
    assert rows(con, "time_to_close") == [[10.0, 17.3, 3, 2]]
    assert rows(con, "time_to_close", component="groupby") == [[21.0, 21.0, 2, 1]]
    assert rows(con, "time_to_close_by_component") == [["Groupby", 21.0, 2, 1], ["IO CSV", 10.0, 1, 1]]


def test_closed_within_30_days(con):
    # issue 5 is too new to count, and issues 1 and 4 closed in time
    assert rows(con, "closed_within_30_days") == [[4, 2, 50.0]]


def test_per_month(con):
    year = {"start": datetime(2026, 1, 1)}
    assert rows(con, "issues_opened_per_month", **year) == [["2026-03", 2], ["2026-05", 1], ["2026-12", 1]]
    assert rows(con, "issues_closed_per_month", **year) == [["2026-04", 1], ["2026-05", 1]]
    assert rows(con, "issues_opened_per_month", issue_type="Enhancement") == [["2026-05", 1]]


def test_backlog_and_trend(con):
    assert rows(con, "open_backlog_by_component") == [["Groupby", 1], ["IO CSV", 1]]
    # 2026 against 2025: IO CSV 2 and 0, Groupby 2 and 1
    assert rows(con, "component_trend") == [["IO CSV", 2, 0, 2], ["Groupby", 2, 1, 1]]


def test_authors_duplicates_types(con):
    assert rows(con, "top_issue_authors") == [["amy", 3], ["bob", 1]]
    assert rows(con, "duplicate_rate") == [[5, 1, 20.0]]
    assert rows(con, "issues_by_type") == [["Bug", 4], ["Enhancement", 1]]


def test_every_metric_runs_with_no_matching_data(con):
    for name in METRICS:
        run_metric(con, name, MetricParams(component="nothing"))


def test_component_value_is_not_run_as_sql(con):
    assert rows(con, "duplicate_rate", component="x' OR '1'='1") == [[0, 0, None]]


@pytest.mark.parametrize("question, metric", list(zip(EXAMPLES, [
    "time_to_close_by_component", "time_to_close", "closed_within_30_days",
    "issues_opened_per_month", "issues_closed_per_month", "open_backlog_by_component",
    "component_trend", "top_issue_authors", "duplicate_rate", "issues_by_type", None])))
def test_examples_match(question, metric):
    found = match(question, COMPONENTS)
    assert (found[0] if found else None) == metric


def test_parameters_are_read():
    _, params = match("How many Missing-data bugs were opened per month in 2024?", COMPONENTS)
    assert (params.component, params.issue_type) == ("Missing-data", "Bug")
    assert (params.start, params.end) == (datetime(2024, 1, 1), datetime(2025, 1, 1))
    _, params = match("median time-to-close in the last 6 months", COMPONENTS)
    assert params.start == datetime(2026, 7, 1)


@pytest.mark.parametrize("question", [
    "How long does it take to close issues with more than 10 comments?",
    "Which component has the fastest time to close?",
    "How many issues were opened per month excluding bugs?",
    "Time to close for Groupby and IO CSV",
    "Who closed the most issues?",
    "How many bugs were opened per month on Windows?",
    "How do I use groupby?",
])
def test_unsupported_questions_do_not_match(question):
    assert match(question, COMPONENTS) is None