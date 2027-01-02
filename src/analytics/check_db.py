"""Data quality checks and sample queries, run on the read only connection."""
from src.analytics.db import connect_readonly

# Each query counts bad rows, so every result should be 0
CHECKS = {
    "duplicate issue numbers": "SELECT count(*) - count(DISTINCT issue_number) FROM fact_issue",
    "empty titles": "SELECT count(*) FROM fact_issue WHERE trim(title) = ''",
    "closed before created": "SELECT count(*) FROM fact_issue WHERE closed_at < created_at",
    "closed without closed_at": "SELECT count(*) FROM fact_issue WHERE state = 'closed' AND closed_at IS NULL",
    "open with closed_at": "SELECT count(*) FROM fact_issue WHERE state = 'open' AND closed_at IS NOT NULL",
    "created after snapshot": "SELECT count(*) FROM fact_issue, meta WHERE created_at >= CAST(snapshot AS TIMESTAMP)",
    "labels without an issue": "SELECT count(*) FROM issue_label ANTI JOIN fact_issue USING (issue_number)",
    "unknown label ids": "SELECT count(*) FROM issue_label ANTI JOIN dim_label USING (label_id)",
    "unknown author ids": "SELECT count(*) FROM fact_issue f ANTI JOIN dim_user u ON f.author_id = u.user_id "
                          "WHERE f.author_id IS NOT NULL",
    "issues with more than 20 labels": "SELECT labels_truncated FROM meta",
}

# Worth knowing, but not errors
INFO = {
    "issues without author": "SELECT count(*) FROM fact_issue WHERE author_id IS NULL",
    "issues without labels": "SELECT count(*) FROM fact_issue ANTI JOIN issue_label USING (issue_number)",
    "first and last created": "SELECT min(created_at), max(created_at) FROM fact_issue",
    "collected at": "SELECT collected_at FROM meta",
}

SAMPLES = {
    "Issues by state": "SELECT state, count(*) FROM fact_issue GROUP BY state ORDER BY state",
    "Opened per year, last 5": "SELECT year(created_at) AS y, count(*) FROM fact_issue "
                               "GROUP BY y ORDER BY y DESC LIMIT 5",
    "Median days to close, by year opened (closed issues only)":
        "SELECT year(created_at) AS y, round(median(date_diff('hour', created_at, closed_at)) / 24, 1), count(*) "
        "FROM fact_issue WHERE closed_at IS NOT NULL GROUP BY y ORDER BY y DESC LIMIT 5",
    "Top 15 components": "SELECT name, count(*) AS n FROM issue_label JOIN dim_label USING (label_id) "
                         "WHERE kind = 'component' GROUP BY name ORDER BY n DESC, name LIMIT 15",
    "Type and status labels": "SELECT kind, name, count(*) AS n FROM issue_label JOIN dim_label USING (label_id) "
                              "WHERE kind <> 'component' GROUP BY kind, name ORDER BY kind, n DESC",
}


def run_checks(con):
    return {name: con.execute(sql).fetchone()[0] for name, sql in CHECKS.items()}


def main():
    con = connect_readonly()
    print("Quality checks (0 is good)")
    for name, bad in run_checks(con).items():
        print(f"  {name}: {bad}")
    print("\nFor information")
    for name, sql in INFO.items():
        print(f"  {name}: {', '.join(str(v) for v in con.execute(sql).fetchone())}")
    for name, sql in SAMPLES.items():
        print(f"\n{name}")
        for row in con.execute(sql).fetchall():
            print("  " + " | ".join(str(v) for v in row))


if __name__ == "__main__":
    main()