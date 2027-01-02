"""Map a question to a governed metric using fixed rules.

The rules are strict on purpose: after removing the date, component, type and metric phrase,
every remaining word must be harmless. Otherwise the metric would ignore part of the question,
so we return None and leave it for the SQL tool."""
import re
from datetime import datetime, timedelta
from src.analytics.metrics import SNAPSHOT_TIME, MetricParams

# Order matters: the more specific metric comes first
PATTERNS = {
    "time_to_close_by_component": [
        r"(which|what) components? (is|are|has|have|take|takes) (the )?(slowest|longest)( median)? "
        r"(time to close|to close|to get closed)",
        r"(slowest|longest) (time to close|closing) (by|per) component",
        r"(median )?time to close (by|per|for each) component",
    ],
    "time_to_close": [
        r"(median |average |mean )?time to close",
        r"how long (does it take|do (issues |they )?take|did it take) to (close|get closed)",
    ],
    "closed_within_30_days": [r"closed within (30 days|a month)", r"30 day close rate"],
    "issues_closed_per_month": [r"(closed|resolved) (each|per|every|by) month", r"monthly closed"],
    "issues_opened_per_month": [
        r"((opened|created|reported|filed) )?(each|per|every|by) month((ly)? (opened|created))?",
        r"monthly( opened| new)?",
    ],
    "open_backlog_by_component": [
        r"(open )?backlog (by|per|for each) component",
        r"open (issues )?(by|per|for each) component",
        r"(which|what) components? (has|have) the (most open|(largest|biggest) (open )?backlog)",
    ],
    "component_trend": [
        r"(which|what) (components?|labels?) (are|is) growing( the)?( fastest)?",
        r"(which|what) (components?|labels?) grew( the)? (fastest|most)",
        r"(fastest )?growing (components|labels)",
        r"(component|label) trends?",
    ],
    "top_issue_authors": [
        r"who (has |have )?(opens|opened|reports|reported|files|filed|creates|created) the most",
        r"top (issue )?(authors|reporters|openers)",
    ],
    "duplicate_rate": [
        r"duplicate (rate|share|percentage)",
        r"(share|percentage|percent|fraction) (of )?((issues|reports) )?(are |were )?duplicates?",
        r"how many( issues| reports)? (are|were) duplicates?",
    ],
    "issues_by_type": [r"(issues|breakdown|count) (of|by|per) (each )?type", r"type breakdown"],
}

FILLER = set("""a an the of in for on to is are was were do does did it we there how many much what
which has have been and with per by issues issue reports report pandas show me give list please
component components label labels labelled labeled tagged median number count total share
percentage percent fraction rate get got over time""".split())

TYPE_WORDS = {"bug": "Bug", "bugs": "Bug", "enhancement": "Enhancement",
              "enhancements": "Enhancement", "regression": "Regression",
              "regressions": "Regression", "performance": "Performance",
              "docs": "Docs", "documentation": "Docs"}


def months_before(months):
    """The first day of the month this many months before the snapshot."""
    total = SNAPSHOT_TIME.year * 12 + SNAPSHOT_TIME.month - 1 - months
    return datetime(total // 12, total % 12 + 1, 1)


def parse_period(text):
    """Return (start, end, matched text). Relative words count back from the snapshot,
    so "this year" is the last year that has data."""
    latest = (SNAPSHOT_TIME - timedelta(days=1)).year
    year = r"(20[0-3]\d)"
    rules = [
        (rf"(between|from) {year} (and|to) {year}", lambda m: (int(m[2]), int(m[4]) + 1)),
        (rf"since {year}", lambda m: (int(m[1]), None)),
        (rf"(in|during) {year}", lambda m: (int(m[2]), int(m[2]) + 1)),
        (r"this year", lambda m: (latest, latest + 1)),
        (r"last year", lambda m: (latest - 1, latest)),
    ]
    for pattern, years in rules:
        m = re.search(rf"\b{pattern}\b", text)
        if m:
            first, after = years(m)
            end = datetime(after, 1, 1) if after else SNAPSHOT_TIME
            return datetime(first, 1, 1), min(end, SNAPSHOT_TIME), m[0]
    m = re.search(r"\b(in |over |during )?(the )?(last|past) (\d{1,3} )?(days?|months?|years?)\b", text)
    if m:
        count = int(m[4] or 1)
        if m[5].startswith("day"):
            return SNAPSHOT_TIME - timedelta(days=count), SNAPSHOT_TIME, m[0]
        months = count * 12 if m[5].startswith("year") else count
        if months <= 300:
            return months_before(months), SNAPSHOT_TIME, m[0]
    return None


def match(question, components):
    """Return (metric name, MetricParams) or None. components is the list of label names."""
    text = " ".join(question.lower().split())
    params = {}

    period = parse_period(text)
    if period:
        params["start"], params["end"], phrase = period
        text = text.replace(phrase, " ", 1)

    for name in sorted(components, key=len, reverse=True):
        pattern = rf"(?<![\w-]){re.escape(name.lower())}(?![\w-])"
        if re.search(pattern, text):
            if "component" in params:
                return None  # two components cannot be expressed
            params["component"] = name
            text = re.sub(pattern, " ", text)

    # Hyphens and punctuation become spaces, so "time-to-close" matches "time to close"
    words = re.sub(r"[^a-z0-9]+", " ", text).split()
    types = {TYPE_WORDS[w] for w in words if w in TYPE_WORDS}
    if len(types) > 1:
        return None
    if types:
        params["issue_type"] = types.pop()
    text = " ".join(w for w in words if w not in TYPE_WORDS)

    for metric, patterns in PATTERNS.items():
        for pattern in patterns:
            m = re.search(rf"\b{pattern}\b", text)
            if m and all(w in FILLER for w in (text[:m.start()] + " " + text[m.end():]).split()):
                return metric, MetricParams(**params)
    return None


def component_names(con):
    rows = con.execute("SELECT name FROM dim_label WHERE kind = 'component'").fetchall()
    return [row[0] for row in rows]