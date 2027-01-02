"""Build the DuckDB file from the saved pages. Safe to run again, it starts fresh."""
from datetime import datetime
import duckdb
from src.analytics.collect import load_pages
from src.analytics.db import DB_FILE
from src.analytics.schema import DDL, SNAPSHOT, dictionary_markdown, label_kind
from src.config import ROOT

BATCH = 1000


def parse_time(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).replace(tzinfo=None) if text else None


def transform(pages):
    """Turn raw pages into rows for the four tables."""
    snapshot = datetime.fromisoformat(SNAPSHOT)
    issues = {}  # by number, so a repeated page cannot create duplicates
    for page in pages:
        for node in page["nodes"]:
            issues[node["number"]] = node

    users, labels, facts, links = {}, {}, [], []
    truncated = 0
    for number, node in sorted(issues.items()):
        created = parse_time(node["createdAt"])
        if created >= snapshot:
            continue
        closed = parse_time(node["closedAt"])
        state = node["state"].lower()
        reason = (node["stateReason"] or "").lower() or None
        # An issue closed after the snapshot was still open at the snapshot
        if closed and closed >= snapshot:
            closed, state, reason = None, "open", None

        author_id = None
        if node["author"]:
            login = node["author"]["login"]
            if login not in users:
                users[login] = (len(users) + 1, login, node["author"]["__typename"] == "Bot")
            author_id = users[login][0]

        names = [n["name"] for n in node["labels"]["nodes"]]
        truncated += node["labels"]["totalCount"] > len(names)
        for name in dict.fromkeys(names):
            if name not in labels:
                labels[name] = (len(labels) + 1, name, label_kind(name))
            links.append((number, labels[name][0]))

        duplicate = reason == "duplicate" or "Duplicate Report" in names
        facts.append((number, node["title"], state, reason, created, closed, author_id,
                      (node["authorAssociation"] or "").lower() or None,
                      node["comments"]["totalCount"], duplicate))
    rows = {"dim_user": list(users.values()), "dim_label": list(labels.values()),
            "fact_issue": facts, "issue_label": links}
    return rows, truncated


def insert(con, table, rows):
    """Insert many rows per statement, which is much faster than one at a time."""
    for start in range(0, len(rows), BATCH):
        batch = rows[start:start + BATCH]
        one = "(" + ", ".join("?" * len(batch[0])) + ")"
        con.execute(f"INSERT INTO {table} VALUES " + ", ".join([one] * len(batch)),
                    [value for row in batch for value in row])


def build(pages, path):
    rows, truncated = transform(pages)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    con = duckdb.connect(str(path))
    con.execute(DDL)
    con.execute("CREATE TABLE meta (snapshot VARCHAR, collected_at VARCHAR, labels_truncated INTEGER)")
    con.execute("BEGIN")
    for table, table_rows in rows.items():
        insert(con, table, table_rows)
    collected = max((p["fetched_at"] for p in pages), default=None)
    con.execute("INSERT INTO meta VALUES (?, ?, ?)", [SNAPSHOT, collected, truncated])
    con.execute("COMMIT")
    con.close()
    return {table: len(table_rows) for table, table_rows in rows.items()}


def main():
    pages = load_pages()
    if not pages:
        raise SystemExit("Run: python -m src.analytics.collect")
    if pages[-1]["has_next"]:
        raise SystemExit("Collection is not finished. Run: python -m src.analytics.collect")
    for table, count in build(pages, DB_FILE).items():
        print(f"{table}: {count} rows")
    (ROOT / "docs" / "DATA_DICTIONARY.md").write_text(dictionary_markdown(), encoding="utf-8")
    print(f"Saved {DB_FILE} and docs/DATA_DICTIONARY.md")


if __name__ == "__main__":
    main()