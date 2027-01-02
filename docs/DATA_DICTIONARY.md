# Data dictionary (pandas issues)

Snapshot: issues created before 2027-01-01 (UTC). Labels and comment counts are as of the collection day. Components are labels that are not a type, status or platform (a hand made list, so a few may be wrong).

## fact_issue

One row is one pandas issue (pull requests are not included).

| Column | Meaning | Example |
|---|---|---|
| issue_number | GitHub issue number | 1234 |
| title | issue title | BUG: groupby drops a column |
| state | open or closed at the snapshot date | closed |
| state_reason | completed, not_planned, duplicate, reopened or empty | completed |
| created_at | when the issue was opened (UTC) | 2024-03-05 10:15:00 |
| closed_at | when it was closed, empty if still open | 2024-04-01 08:00:00 |
| author_id | who opened it, joins dim_user, empty for deleted accounts | 17 |
| author_association | member, contributor, none and similar | contributor |
| comment_count | number of comments when collected | 4 |
| is_duplicate | true if closed as duplicate or labelled Duplicate Report | false |

## dim_user

One row is one GitHub account that opened an issue.

| Column | Meaning | Example |
|---|---|---|
| user_id | internal id | 17 |
| login | GitHub user name | octocat |
| is_bot | true for bot accounts | false |

## dim_label

One row is one label.

| Column | Meaning | Example |
|---|---|---|
| label_id | internal id | 3 |
| name | label text | Groupby |
| kind | component, type, status or platform | component |

## issue_label

One row is one label on one issue.

| Column | Meaning | Example |
|---|---|---|
| issue_number | joins fact_issue | 1234 |
| label_id | joins dim_label | 3 |
