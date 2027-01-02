"""Tables and data dictionary. Later phases show the dictionary to the SQL writing model."""

# Only issues created before this moment are loaded (UTC), so gold results stay stable
SNAPSHOT = "2027-01-01T00:00:00"

# Label kinds, sorted by hand. Any label not listed here counts as a component.
TYPE_LABELS = {"Bug", "Enhancement", "Performance", "Regression", "Docs", "API Design",
               "Usage Question", "Feature Request", "Refactor", "Testing", "Clean",
               "Compat", "Deprecate", "API - Consistency", "Code Style", "Segfault",
               "Unreliable Test", "Change Default Keyword/Option Request", "New Option Request",
               "IO Format Request", "ExtensionArray - New Method Request"}
STATUS_LABELS = {"Needs Triage", "Needs Info", "Needs Discussion", "Needs Tests",
                 "Needs Reproducible Example", "Closing Candidate", "Stale", "good first issue",
                 "Duplicate Report", "Blocker", "Blocker for rc", "Invalid", "Won't Fix",
                 "Upstream issue", "Master Tracker", "Admin", "Community", "Release",
                 "Hindsight", "Vote", "Roadmap"}
PLATFORM_LABELS = {"Windows", "Linux", "OS X", "ARM", "32bit", "Free Threading",
                   "Python 3.12", "Python 3.13", "Python 3.14", "Python 3.15"}

DDL = """
CREATE TABLE dim_user (
    user_id INTEGER PRIMARY KEY,
    login VARCHAR NOT NULL,
    is_bot BOOLEAN NOT NULL
);
CREATE TABLE dim_label (
    label_id INTEGER PRIMARY KEY,
    name VARCHAR NOT NULL,
    kind VARCHAR NOT NULL
);
CREATE TABLE fact_issue (
    issue_number INTEGER PRIMARY KEY,
    title VARCHAR NOT NULL,
    state VARCHAR NOT NULL,
    state_reason VARCHAR,
    created_at TIMESTAMP NOT NULL,
    closed_at TIMESTAMP,
    author_id INTEGER,
    author_association VARCHAR,
    comment_count INTEGER NOT NULL,
    is_duplicate BOOLEAN NOT NULL
);
CREATE TABLE issue_label (
    issue_number INTEGER NOT NULL,
    label_id INTEGER NOT NULL,
    PRIMARY KEY (issue_number, label_id)
);
"""

# table: (what one row is, [(column, meaning, example)])
DICTIONARY = {
    "fact_issue": ("one pandas issue (pull requests are not included)", [
        ("issue_number", "GitHub issue number", "1234"),
        ("title", "issue title", "BUG: groupby drops a column"),
        ("state", "open or closed at the snapshot date", "closed"),
        ("state_reason", "completed, not_planned, duplicate, reopened or empty", "completed"),
        ("created_at", "when the issue was opened (UTC)", "2024-03-05 10:15:00"),
        ("closed_at", "when it was closed, empty if still open", "2024-04-01 08:00:00"),
        ("author_id", "who opened it, joins dim_user, empty for deleted accounts", "17"),
        ("author_association", "member, contributor, none and similar", "contributor"),
        ("comment_count", "number of comments when collected", "4"),
        ("is_duplicate", "true if closed as duplicate or labelled Duplicate Report", "false"),
    ]),
    "dim_user": ("one GitHub account that opened an issue", [
        ("user_id", "internal id", "17"),
        ("login", "GitHub user name", "octocat"),
        ("is_bot", "true for bot accounts", "false"),
    ]),
    "dim_label": ("one label", [
        ("label_id", "internal id", "3"),
        ("name", "label text", "Groupby"),
        ("kind", "component, type, status or platform", "component"),
    ]),
    "issue_label": ("one label on one issue", [
        ("issue_number", "joins fact_issue", "1234"),
        ("label_id", "joins dim_label", "3"),
    ]),
}


def label_kind(name):
    if name in TYPE_LABELS:
        return "type"
    if name in STATUS_LABELS:
        return "status"
    if name in PLATFORM_LABELS:
        return "platform"
    return "component"


def dictionary_markdown():
    lines = ["# Data dictionary (pandas issues)", "",
             f"Snapshot: issues created before {SNAPSHOT[:10]} (UTC). "
             "Labels and comment counts are as of the collection day. "
             "Components are labels that are not a type, status or platform (a hand made list, "
             "so a few may be wrong).", ""]
    for table, (row, columns) in DICTIONARY.items():
        lines += [f"## {table}", "", f"One row is {row}.", "",
                  "| Column | Meaning | Example |", "|---|---|---|"]
        lines += [f"| {c} | {meaning} | {example} |" for c, meaning, example in columns]
        lines.append("")
    return "\n".join(lines)