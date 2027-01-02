"""Download metadata for every pandas issue. No bodies and no LLM tokens.

Each page is saved as one line, so a stopped run continues from the last saved page."""
import json
import math
import time
from datetime import datetime, timezone
import requests
from src.config import GITHUB_TOKEN, RAW_DIR

REPO_OWNER = "pandas-dev"
REPO_NAME = "pandas"
PAGE_SIZE = 100
PAGES_FILE = RAW_DIR / "v3_issue_pages.jsonl"

QUERY = """
query($owner: String!, $name: String!, $size: Int!, $cursor: String) {
  rateLimit { remaining resetAt }
  repository(owner: $owner, name: $name) {
    issues(first: $size, after: $cursor, orderBy: {field: CREATED_AT, direction: ASC}) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        number title state stateReason createdAt closedAt authorAssociation
        author { login __typename }
        comments { totalCount }
        labels(first: 20) { totalCount nodes { name } }
      }
    }
  }
}
"""


def fetch_page(cursor, size=PAGE_SIZE):
    """Return (data, bytes downloaded). Retries short failures."""
    variables = {"owner": REPO_OWNER, "name": REPO_NAME, "size": size, "cursor": cursor}
    for attempt in range(5):
        try:
            resp = requests.post("https://api.github.com/graphql",
                                 json={"query": QUERY, "variables": variables},
                                 headers={"Authorization": f"Bearer {GITHUB_TOKEN}"}, timeout=60)
            body = resp.json()
            if resp.status_code == 200 and "errors" not in body:
                return body["data"], len(resp.content)
            print(f"GitHub returned {resp.status_code}: {body.get('errors') or body.get('message')}")
        except (requests.RequestException, ValueError) as e:
            print(f"Request failed: {type(e).__name__}")
        time.sleep(5 * (attempt + 1))
    raise SystemExit("GitHub kept failing. Run the same command again to resume.")


def load_pages(path=PAGES_FILE):
    """Read saved pages. A half written last line (after Ctrl+C) is removed."""
    if not path.exists():
        return []
    pages, good_lines, damaged = [], [], False
    # split on newline only, because issue titles can contain other line break characters
    for line in path.read_text(encoding="utf-8").split("\n"):
        if not line:
            continue
        try:
            pages.append(json.loads(line))
            good_lines.append(line)
        except json.JSONDecodeError:
            damaged = True
            break
    if damaged:
        path.write_text("".join(ln + "\n" for ln in good_lines), encoding="utf-8")
    return pages


def main():
    if not GITHUB_TOKEN:
        raise SystemExit("GITHUB_TOKEN missing in .env")
    pages = load_pages()
    if pages and not pages[-1]["has_next"]:
        print(f"Already complete: {sum(len(p['nodes']) for p in pages)} issues in {PAGES_FILE}")
        return

    # Ask for one issue only, to learn the real total before downloading
    probe, _ = fetch_page(None, size=1)
    total = probe["repository"]["issues"]["totalCount"]
    have = sum(len(p["nodes"]) for p in pages)
    left = math.ceil(max(total - have, 0) / PAGE_SIZE)
    print(f"Issues in {REPO_OWNER}/{REPO_NAME}: {total}. Already saved: {have}.")
    print(f"About {left} requests left, roughly {left * 2 // 60} to {left * 5 // 60 + 1} minutes.")
    print(f"Rough download: {(total - have) * 1.2 / 1000:.0f} MB or less.")
    if input("Type yes to download: ").strip().lower() != "yes":
        print("Stopped. Nothing was downloaded.")
        return

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    cursor = pages[-1]["cursor"] if pages else None
    downloaded, start = 0, time.time()
    while True:
        data, size = fetch_page(cursor)
        issues = data["repository"]["issues"]
        cursor = issues["pageInfo"]["endCursor"] or cursor
        page = {"fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "cursor": cursor, "has_next": issues["pageInfo"]["hasNextPage"],
                "nodes": issues["nodes"]}
        with open(PAGES_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(page) + "\n")
        have += len(issues["nodes"])
        downloaded += size
        print(f"{have}/{total} issues, {downloaded / 1e6:.1f} MB, {(time.time() - start) / 60:.1f} min")
        if not page["has_next"]:
            break
        if data["rateLimit"]["remaining"] < 50:
            raise SystemExit(f"Near the GitHub limit. Run again after {data['rateLimit']['resetAt']}.")
        time.sleep(0.5)
    print("Done.")


if __name__ == "__main__":
    main()