import duckdb
import pytest
from src.analytics.build_db import build
from src.analytics.check_db import SAMPLES, run_checks
from src.analytics.collect import load_pages
from src.analytics.db import connect_readonly
from src.analytics.schema import DICTIONARY


def issue(number, created="2024-01-01T00:00:00Z", closed=None, labels=(), author="amy"):
    return {"number": number, "title": f"issue {number}", "state": "CLOSED" if closed else "OPEN",
            "stateReason": "COMPLETED" if closed else None, "createdAt": created, "closedAt": closed,
            "authorAssociation": "NONE",
            "author": {"login": author, "__typename": "User"} if author else None,
            "comments": {"totalCount": 2},
            "labels": {"totalCount": len(labels), "nodes": [{"name": n} for n in labels]}}


@pytest.fixture
def db(tmp_path):
    nodes = [issue(1, closed="2024-01-03T00:00:00Z", labels=["Bug", "Groupby"]),
             issue(2, labels=["Duplicate Report"], author=None),
             issue(3, closed="2027-01-02T00:00:00Z"),
             issue(4, created="2027-01-01T00:00:00Z")]
    page = {"fetched_at": "2027-01-02T00:00:00+00:00", "cursor": "x", "has_next": False, "nodes": nodes}
    path = tmp_path / "test.duckdb"
    build([page, page], path)  # the repeated page must not duplicate rows
    con = connect_readonly(path)
    yield con
    con.close()


def test_rows_and_quality(db):
    assert db.execute("SELECT count(*) FROM fact_issue").fetchone()[0] == 3
    assert all(bad == 0 for bad in run_checks(db).values())
    for sql in SAMPLES.values():
        db.execute(sql).fetchall()


def test_snapshot_rule(db):
    row = db.execute("SELECT state, closed_at FROM fact_issue WHERE issue_number = 3").fetchone()
    assert row == ("open", None)


def test_labels_and_duplicates(db):
    kinds = dict(db.execute("SELECT name, kind FROM dim_label").fetchall())
    assert kinds == {"Bug": "type", "Groupby": "component", "Duplicate Report": "status"}
    assert db.execute("SELECT issue_number FROM fact_issue WHERE is_duplicate").fetchall() == [(2,)]


def test_dictionary_matches_tables(db):
    for table, (_, columns) in DICTIONARY.items():
        real = [row[0] for row in db.execute(f"DESCRIBE {table}").fetchall()]
        assert real == [c[0] for c in columns]


@pytest.mark.parametrize("sql", [
    "DELETE FROM fact_issue",
    "DROP TABLE dim_user",
    "CREATE TABLE x (a INTEGER)",
    "SET enable_external_access = true",
])
def test_writes_are_blocked(db, sql):
    with pytest.raises(duckdb.Error):
        db.execute(sql)


def test_cannot_touch_files(db, tmp_path):
    secret = tmp_path / "secret.csv"
    secret.write_text("key\nabc\n", encoding="utf-8")
    for sql in [f"SELECT * FROM read_csv('{secret.as_posix()}')",
                f"SELECT * FROM '{secret.as_posix()}'",
                f"COPY dim_user TO '{(tmp_path / 'out.csv').as_posix()}'",
                f"ATTACH '{(tmp_path / 'other.duckdb').as_posix()}'"]:
        with pytest.raises(duckdb.Error):
            db.execute(sql)


def test_damaged_last_line_is_dropped(tmp_path):
    path = tmp_path / "pages.jsonl"
    path.write_text('{"nodes": []}\n{"nodes": [', encoding="utf-8")
    assert len(load_pages(path)) == 1
    assert path.read_text(encoding="utf-8") == '{"nodes": []}\n'