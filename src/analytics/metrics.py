"""Governed metrics: vetted SQL with a few safe parameters. No LLM is involved."""
from datetime import datetime, timedelta
from pydantic import BaseModel, Field
from src.analytics.schema import SNAPSHOT

SNAPSHOT_TIME = datetime.fromisoformat(SNAPSHOT)
FIRST_DAY = datetime(2000, 1, 1)
MIN_CLOSED = 20  # components with fewer closed issues are left out of rankings


class MetricParams(BaseModel):
    """Tool input. start is included, end is not."""
    start: datetime = FIRST_DAY
    end: datetime = SNAPSHOT_TIME
    component: str | None = None
    issue_type: str | None = None
    limit: int | None = Field(default=None, ge=1, le=300)


class MetricResult(BaseModel):
    """Tool output."""
    metric: str
    description: str
    sql: str
    params: dict
    columns: list[str]
    rows: list[list]


class Metric(BaseModel):
    description: str
    select: str
    limit: int
    date_column: str = "created_at"


# Every metric reads from base, so all of them filter dates, component and type the same way
BASE = """WITH base AS (
    SELECT * FROM fact_issue f
    WHERE f.{date_column} >= $start AND f.{date_column} < $end
      AND (CAST($component AS VARCHAR) IS NULL OR EXISTS (
           SELECT 1 FROM issue_label il JOIN dim_label l USING (label_id)
           WHERE il.issue_number = f.issue_number AND l.kind = 'component'
             AND lower(l.name) = lower(CAST($component AS VARCHAR))))
      AND (CAST($issue_type AS VARCHAR) IS NULL OR EXISTS (
           SELECT 1 FROM issue_label il JOIN dim_label l USING (label_id)
           WHERE il.issue_number = f.issue_number AND l.kind = 'type'
             AND lower(l.name) = lower(CAST($issue_type AS VARCHAR))))
)
"""

DAYS_TO_CLOSE = "date_diff('hour', created_at, closed_at) / 24.0"

# Joins each issue in base to its component labels
BY_COMPONENT = """FROM base b
JOIN issue_label il ON il.issue_number = b.issue_number
JOIN dim_label l ON l.label_id = il.label_id AND l.kind = 'component'
WHERE (CAST($component AS VARCHAR) IS NULL OR lower(l.name) = lower(CAST($component AS VARCHAR)))
"""

METRICS = {
    "time_to_close": Metric(
        description="Median and mean days from opening to closing. Only closed issues are counted, "
                    "so recent periods look faster. still_open shows how many are left out.",
        select=f"""SELECT round(median({DAYS_TO_CLOSE}), 1) AS median_days,
       round(avg({DAYS_TO_CLOSE}), 1) AS mean_days,
       count(closed_at) AS closed_issues,
       count(*) - count(closed_at) AS still_open
FROM base""",
        limit=1),
    "time_to_close_by_component": Metric(
        description=f"Components ranked by slowest median days to close. Closed issues only, "
                    f"components with under {MIN_CLOSED} closed issues are left out.",
        select=f"""SELECT l.name AS component, round(median({DAYS_TO_CLOSE}), 1) AS median_days,
       count(closed_at) AS closed_issues, count(*) - count(closed_at) AS still_open
{BY_COMPONENT}GROUP BY l.name
HAVING count(closed_at) >= MIN_CLOSED_ISSUES
ORDER BY median_days DESC, component""",
        limit=10),
    "closed_within_30_days": Metric(
        description="Share of issues closed within 30 days. Only issues at least 30 days old at the "
                    "snapshot are counted, so periods can be compared fairly.",
        select="""SELECT count(*) AS issues,
       count(*) FILTER (WHERE date_diff('hour', created_at, closed_at) <= 720) AS closed_in_30_days,
       round(100.0 * count(*) FILTER (WHERE date_diff('hour', created_at, closed_at) <= 720)
             / nullif(count(*), 0), 1) AS percent
FROM base""",
        limit=1),
    "issues_opened_per_month": Metric(
        description="Issues opened in each month. Months with no issues are not listed.",
        select="""SELECT strftime(created_at, '%Y-%m') AS month, count(*) AS opened
FROM base GROUP BY month ORDER BY month""",
        limit=300),
    "issues_closed_per_month": Metric(
        description="Issues closed in each month, by closing date.",
        select="""SELECT strftime(closed_at, '%Y-%m') AS month, count(*) AS closed
FROM base GROUP BY month ORDER BY month""",
        limit=300, date_column="closed_at"),
    "open_backlog_by_component": Metric(
        description="Issues still open at the snapshot, per component. One issue can have "
                    "several components.",
        select=f"""SELECT l.name AS component, count(*) AS open_issues
{BY_COMPONENT}  AND b.state = 'open'
GROUP BY l.name ORDER BY open_issues DESC, component""",
        limit=10),
    "component_trend": Metric(
        description="Change in issues opened: the 12 months before the end date against the "
                    "12 months before that. Sorted by the largest increase.",
        select=f"""SELECT l.name AS component,
       count(*) FILTER (WHERE b.created_at >= $end - INTERVAL 1 YEAR) AS last_12_months,
       count(*) FILTER (WHERE b.created_at < $end - INTERVAL 1 YEAR) AS previous_12_months,
       count(*) FILTER (WHERE b.created_at >= $end - INTERVAL 1 YEAR)
         - count(*) FILTER (WHERE b.created_at < $end - INTERVAL 1 YEAR) AS change
{BY_COMPONENT}GROUP BY l.name ORDER BY change DESC, last_12_months DESC, component""",
        limit=10),
    "top_issue_authors": Metric(
        description="People who opened the most issues. Bots and deleted accounts are left out.",
        select="""SELECT u.login, count(*) AS issues_opened
FROM base b JOIN dim_user u ON u.user_id = b.author_id
WHERE NOT u.is_bot
GROUP BY u.login ORDER BY issues_opened DESC, u.login""",
        limit=10),
    "duplicate_rate": Metric(
        description="Share of issues closed as duplicate or labelled Duplicate Report.",
        select="""SELECT count(*) AS issues, count(*) FILTER (WHERE is_duplicate) AS duplicates,
       round(100.0 * count(*) FILTER (WHERE is_duplicate) / nullif(count(*), 0), 1) AS percent
FROM base""",
        limit=1),
    "issues_by_type": Metric(
        description="Issues per type label. One issue can have several types or none.",
        select="""SELECT l.name AS type, count(*) AS issues
FROM base b
JOIN issue_label il ON il.issue_number = b.issue_number
JOIN dim_label l ON l.label_id = il.label_id AND l.kind = 'type'
GROUP BY l.name ORDER BY issues DESC, type""",
        limit=30),
}


def adjust(name, params):
    """Apply the date rules that belong to one metric."""
    if name == "closed_within_30_days":
        return params.model_copy(update={"end": min(params.end, SNAPSHOT_TIME - timedelta(days=30))})
    if name == "component_trend":
        # Always two 12 month windows ending at the end date
        return params.model_copy(update={"start": params.end.replace(year=params.end.year - 2)})
    return params


def run_metric(con, name, params=None):
    metric = METRICS[name]
    params = adjust(name, params or MetricParams())
    select = metric.select.replace("MIN_CLOSED_ISSUES", str(int(MIN_CLOSED)))
    sql = BASE.format(date_column=metric.date_column) + select + "\nLIMIT $limit"
    values = params.model_dump()
    values["limit"] = params.limit or metric.limit
    cursor = con.execute(sql, values)
    columns = [c[0] for c in cursor.description]
    return MetricResult(metric=name, description=metric.description, sql=sql, params=values,
                        columns=columns, rows=[list(row) for row in cursor.fetchall()])