"""Check which repo has enough duplicate issues with a known original."""
import re
import requests
from src.config import GITHUB_TOKEN

SEARCHES = [
    'repo:microsoft/vscode is:issue label:"*duplicate"',
    'repo:flutter/flutter is:issue label:"r: duplicate"',
    'repo:pandas-dev/pandas is:issue label:"Duplicate Report"',
    'repo:microsoft/vscode is:issue reason:duplicate',
    'repo:flutter/flutter is:issue reason:duplicate',
    'repo:pandas-dev/pandas is:issue reason:duplicate',
]

QUERY = """
query($q: String!) {
  search(query: $q, type: ISSUE, first: 25) {
    issueCount
    nodes {
      ... on Issue {
        comments(last: 10) { nodes { body } }
        timelineItems(last: 5, itemTypes: [MARKED_AS_DUPLICATE_EVENT]) {
          nodes { ... on MarkedAsDuplicateEvent { canonical { ... on Issue { number } } } }
        }
      }
    }
  }
}
"""

TEXT_RE = re.compile(r"(?:duplicate of|dupe of|/duplicate)\s+(?:#|https://github\.com/\S+/issues/)(\d+)",
                     flags=re.IGNORECASE)


def has_original(issue):
    events = issue.get("timelineItems", {}).get("nodes", [])
    if any(e and e.get("canonical") for e in events):
        return True
    comments = issue.get("comments", {}).get("nodes", [])
    return any(TEXT_RE.search(c["body"] or "") for c in comments)


def main():
    if not GITHUB_TOKEN:
        raise SystemExit("GITHUB_TOKEN missing in .env")
    for q in SEARCHES:
        resp = requests.post("https://api.github.com/graphql",
                             json={"query": QUERY, "variables": {"q": q}},
                             headers={"Authorization": f"Bearer {GITHUB_TOKEN}"}, timeout=60)
        data = resp.json()
        if resp.status_code != 200 or "errors" in data:
            print(f"{q}\n  error: {data.get('errors') or data}")
            continue
        result = data["data"]["search"]
        sample = [n for n in result["nodes"] if n]
        found = sum(has_original(n) for n in sample)
        print(f"{q}\n  total: {result['issueCount']}  original found: {found}/{len(sample)}")


if __name__ == "__main__":
    main()