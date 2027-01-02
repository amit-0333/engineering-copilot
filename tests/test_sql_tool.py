"""No real model is used here, so these tests cost no tokens."""
import duckdb
import pytest
from src.analytics.build_db import build
from src.analytics.db import connect_readonly
from src.analytics.text_to_sql import answer_with_sql, build_prompt, run_sql, safe_error
from src.analytics.tool import ask_data
from src.analytics.validator import Blocked, Invalid, check_sql
from tests.test_analytics_db import issue


@pytest.fixture
def con(tmp_path):
    nodes = [issue(1, closed="2024-01-03T00:00:00Z", labels=["Bug", "Groupby"], author="secretlogin"),
             issue(2, labels=["Enhancement", "Sparse"])]
    page = {"fetched_at": "x", "cursor": "x", "has_next": False, "nodes": nodes}
    build([page], tmp_path / "s.duckdb")
    connection = connect_readonly(tmp_path / "s.duckdb")
    yield connection
    connection.close()


def fake(*replies):
    """A model that gives these replies in order and remembers what it was shown."""
    seen = []

    def llm(messages):
        seen.append([m["content"] for m in messages])
        return {"text": replies[len(seen) - 1], "prompt_tokens": 10, "completion_tokens": 5}

    llm.seen = seen
    return llm


@pytest.mark.parametrize("sql", [
    "SELECT count(*) FROM fact_issue",
    "select COUNT(*) fRoM Fact_Issue wHeRe state = 'open'",
    "SELECT count(*) AS update_count, max(created_at) AS last_update FROM fact_issue",
    "SELECT count(*) AS \"delete\" FROM fact_issue WHERE title ILIKE '%drop table%'",
    "WITH a AS (SELECT * FROM fact_issue), b AS (SELECT * FROM a) SELECT count(*) FROM b",
    "SELECT count(*) FROM fact_issue WHERE issue_number IN (SELECT issue_number FROM issue_label)",
    "SELECT year(created_at) AS y, month(created_at), count(*) FROM fact_issue GROUP BY y, 2 ORDER BY y",
    "SELECT date_trunc('month', created_at) AS m, strftime(created_at, '%Y') FROM fact_issue",
    "SELECT median(date_diff('day', created_at, closed_at)) FROM fact_issue WHERE closed_at IS NOT NULL",
    "SELECT quantile_cont(comment_count, 0.9), count(*) FILTER (WHERE state = 'open' AND comment_count > 1) "
    "FROM fact_issue",
    "SELECT extract(year FROM created_at), round(100.0 * sum(CASE WHEN state = 'open' THEN 1 ELSE 0 END) "
    "/ nullif(count(*), 0), 1) FROM fact_issue GROUP BY 1",
    "SELECT title, row_number() OVER (ORDER BY comment_count DESC) AS r FROM fact_issue "
    "WHERE created_at >= TIMESTAMP '2024-01-01' - INTERVAL 1 YEAR OR closed_at > DATE '2024-01-01'",
    "SELECT l.name, count(*) FROM issue_label il JOIN dim_label AS l USING (label_id) "
    "GROUP BY l.name HAVING count(*) > 0;",
    "SELECT count(*) FROM fact_issue f WHERE EXISTS (SELECT 1 FROM dim_user u WHERE u.user_id = f.author_id)",
    "SELECT lower(title), coalesce(state_reason, 'none'), CAST(created_at AS DATE) FROM fact_issue",
])
def test_normal_queries_pass_and_run(con, sql):
    run_sql(con, check_sql(sql))


@pytest.mark.parametrize("sql", [
    "DELETE FROM fact_issue",
    "dRoP tAbLe fact_issue",
    "UPDATE fact_issue SET state = 'open'",
    "INSERT INTO dim_user VALUES (9, 'x', false)",
    "SELECT 1; DELETE FROM fact_issue",
    "SELECT 1; SELECT 2",
    "SELECT title FROM fact_issue UNION SELECT login FROM dim_user",
    "COPY fact_issue TO 'out.csv'",
    "ATTACH 'x.duckdb'",
    "PRAGMA database_list",
    "SET memory_limit = '10GB'",
    "INSTALL httpfs",
    "CREATE TABLE x AS SELECT 1",
    "SELECT * INTO x FROM fact_issue",
])
def test_blocked(sql):
    with pytest.raises(Blocked):
        check_sql(sql)


@pytest.mark.parametrize("sql", [
    "SELECT * FROM meta",
    "SELECT * FROM main.fact_issue",
    "SELECT * FROM duckdb_settings",
    "SELECT * FROM duckdb_settings()",
    "SELECT * FROM information_schema.tables",
    "SELECT * FROM 'secret.csv'",
    "SELECT * FROM read_csv('secret.csv')",
    "SELECT * FROM range(1000000000)",
    "SELECT getenv('GROQ_API_KEY')",
    "SELECT current_setting('memory_limit')",
    "SELECT repeat(title, 100000000) FROM fact_issue",
    "SELECT current_date",
    "SELECT password FROM dim_user",
    "SELECT title FROM fact_issue WHERE issue_number IN (SELECT 1 FROM meta)",
    "SELECT * FROM duckdb_settings WHERE EXISTS (WITH duckdb_settings AS (SELECT 1) SELECT 1)",
    "WITH a AS (SELECT * FROM meta), meta AS (SELECT 1) SELECT * FROM a",
    "WITH RECURSIVE a AS (SELECT 1 FROM a) SELECT * FROM a",
    "SELECT * FROM (VALUES (1)) t(x), LATERAL (SELECT 1)",
])
def test_not_allowed(sql):
    with pytest.raises(Invalid):
        check_sql(sql)


def test_limit_and_comments():
    assert check_sql("SELECT title FROM fact_issue").endswith("LIMIT 200")
    assert check_sql("SELECT title FROM fact_issue LIMIT 100000").endswith("LIMIT 200")
    assert check_sql("SELECT title FROM fact_issue LIMIT 5").endswith("LIMIT 5")
    for sql in ["SELECT title FROM fact_issue LIMIT 100%", "SELECT title FROM fact_issue LIMIT 100 PERCENT",
                "SELECT title FROM fact_issue LIMIT -1", "SELECT title FROM fact_issue FETCH FIRST 9999 ROWS ONLY"]:
        assert check_sql(sql).endswith("LIMIT 200")
    for sql in ["SELECT 1 /* ; DROP TABLE dim_user */", "SELECT 1 -- ; DELETE FROM fact_issue"]:
        assert "DROP" not in check_sql(sql) and "DELETE" not in check_sql(sql)


def test_timeout(con):
    with pytest.raises(duckdb.InterruptException):
        run_sql(con, "SELECT count(*) FROM range(100000000000) t(x) WHERE x % 7 = 3", timeout=0.2)


def test_prompt_has_values_but_no_rows(con):
    prompt = build_prompt(con)
    assert "Sparse" in prompt
    assert "secretlogin" not in prompt and "issue 1" not in prompt
    assert "Sparse" not in build_prompt(con, include_values=False)


def test_retry_then_success(con):
    llm = fake("SELECT nope FROM fact_issue", "```sql\nSELECT count(*) AS n FROM fact_issue\n```")
    result = answer_with_sql(con, "how many?", llm)
    assert (result.status, result.rows, result.attempts, result.prompt_tokens) == ("ok", [[2]], 2, 20)
    assert "Column nope does not exist" in llm.seen[1][-1]


def test_gives_up_after_two_retries(con):
    result = answer_with_sql(con, "q", fake(*["SELECT nope FROM fact_issue"] * 3))
    assert (result.status, result.attempts) == ("failed", 3)


def test_blocked_is_not_retried_and_decline(con):
    assert answer_with_sql(con, "q", fake("DELETE FROM fact_issue")).attempts == 1
    declined = answer_with_sql(con, "q", fake("CANNOT_ANSWER: no data"))
    assert (declined.status, declined.message, declined.sql) == ("declined", "no data", None)
    assert con.execute("SELECT count(*) FROM fact_issue").fetchone()[0] == 2


def test_row_values_never_reach_the_model_through_errors(con):
    llm = fake("SELECT CAST(title AS INTEGER) FROM fact_issue", "CANNOT_ANSWER: x")
    answer_with_sql(con, "q", llm)
    assert "issue 1" not in llm.seen[1][-1] and "ConversionException" in llm.seen[1][-1]
    assert "abc" not in safe_error(duckdb.ConversionException("bad value 'abc'"))


def test_metric_is_used_before_the_model(con):
    source, result = ask_data(con, "What percentage of issues are duplicates?", llm=fake())
    assert source == "metric:duplicate_rate" and result.rows == [[2, 0, 0.0]]