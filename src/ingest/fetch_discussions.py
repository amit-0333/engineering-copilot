import json
import time
import requests
from datetime import datetime, timedelta, timezone
from src.config import GITHUB_TOKEN, REPO_OWNER, REPO_NAME, DISCUSSION_YEARS, RAW_DIR

URL = "https://api.github.com/graphql"

# GraphQL: we ask for exactly the fields we need, newest discussions first.
QUERY = """
query($owner: String!, $name: String!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    discussions(first: 50, after: $cursor, orderBy: {field: CREATED_AT, direction: DESC}) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number title body url createdAt isAnswered
        category { name }
        answer { body url createdAt author { login } }
      }
    }
  }
}
"""


def post_query(cursor):
    headers = {"Authorization": f"Bearer {GITHUB_TOKEN}"}
    payload = {"query": QUERY, "variables": {"owner": REPO_OWNER, "name": REPO_NAME, "cursor": cursor}}
    for attempt in range(5):  # retry with backoff on failures
        try:
            r = requests.post(URL, json=payload, headers=headers, timeout=60)
            data = r.json()
            if r.status_code == 200 and "errors" not in data:
                return data["data"]["repository"]["discussions"]
            print(f"Attempt {attempt + 1} failed: {r.status_code} {data.get('errors') or data.get('message')}")
        except requests.RequestException as e:
            print(f"Attempt {attempt + 1} network error: {e}")
        time.sleep(2 ** attempt)
    raise RuntimeError("GitHub API kept failing")


def main():
    if not GITHUB_TOKEN:
        raise SystemExit("GITHUB_TOKEN missing in .env")
    cutoff = datetime.now(timezone.utc) - timedelta(days=365 * DISCUSSION_YEARS)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RAW_DIR / "discussions.jsonl"

    cursor, seen, saved, done = None, 0, 0, False
    with open(out_path, "w", encoding="utf-8") as f:
        while not done:
            page = post_query(cursor)
            for d in page["nodes"]:
                created = datetime.fromisoformat(d["createdAt"].replace("Z", "+00:00"))
                if created < cutoff:
                    done = True
                    break
                seen += 1
                if d["isAnswered"] and d["answer"]:  # keep only answered ones
                    f.write(json.dumps(d, ensure_ascii=False) + "\n")
                    saved += 1
            print(f"Seen {seen}, saved answered {saved}")
            if not page["pageInfo"]["hasNextPage"]:
                break
            cursor = page["pageInfo"]["endCursor"]
            time.sleep(0.5)  # be polite to the API
    print(f"Done. Saved {saved} answered discussions to {out_path}")


if __name__ == "__main__":
    main()