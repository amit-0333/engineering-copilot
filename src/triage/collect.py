"""Download pandas issues and build the duplicate detection eval set."""
import json
import random
import re
import time
import requests
from src.config import GITHUB_TOKEN, PROCESSED_DIR, ROOT

REPO = "pandas-dev/pandas"
DUP_LABEL = "Duplicate Report"
MAX_PAIRS = 300
NEGATIVES = 200
YEARS = range(2015, 2027)
PER_YEAR = 180
PAIRS_FILE = ROOT / "evals" / "triage_pairs.json"
ISSUES_FILE = PROCESSED_DIR / "triage_issues.json"

FIELDS = "number title body createdAt labels(first: 10) { nodes { name } }"
DUP_FIELDS = FIELDS + """
  comments(last: 10) { nodes { body } }
  timelineItems(last: 5, itemTypes: [MARKED_AS_DUPLICATE_EVENT]) {
    nodes { ... on MarkedAsDuplicateEvent { canonical { ... on Issue { number } } } }
  }"""

TEXT_RE = re.compile(r"(?:duplicate of|dupe of|/duplicate)\s+(?:#|https://github\.com/pandas-dev/pandas/issues/)(\d+)",
                     flags=re.IGNORECASE)
REF_RE = re.compile(r"https?://github\.com/\S+/(?:issues|pull)/\d+\S*|(?:GH|gh)?#\d+")


def run_query(query, variables=None):
    for attempt in range(4):
        try:
            resp = requests.post("https://api.github.com/graphql",
                                 json={"query": query, "variables": variables or {}},
                                 headers={"Authorization": f"Bearer {GITHUB_TOKEN}"}, timeout=60)
            if resp.status_code == 200 and resp.json().get("data"):
                return resp.json()["data"]
            print(f"GitHub returned {resp.status_code}, retrying")
        except requests.RequestException as e:
            print(f"Request failed: {type(e).__name__}, retrying")
        time.sleep(5 * (attempt + 1))
    raise SystemExit("GitHub kept failing. Run the command again later.")


def search(q, fields, limit):
    query = ("query($q: String!, $after: String) { search(query: $q, type: ISSUE, first: 50, after: $after) "
             "{ pageInfo { hasNextPage endCursor } nodes { ... on Issue { " + fields + " } } } }")
    nodes, after = [], None
    while len(nodes) < limit:
        result = run_query(query, {"q": q, "after": after})["search"]
        nodes += [n for n in result["nodes"] if n]
        if not result["pageInfo"]["hasNextPage"]:
            break
        after = result["pageInfo"]["endCursor"]
    return nodes[:limit]


def fetch_numbers(numbers):
    owner, name = REPO.split("/")
    found = []
    for start in range(0, len(numbers), 40):
        parts = " ".join(f"n{n}: issue(number: {n}) {{ {FIELDS} }}" for n in numbers[start:start + 40])
        data = run_query(f'query {{ repository(owner: "{owner}", name: "{name}") {{ {parts} }} }}')
        # A number that belongs to a pull request comes back empty
        found += [v for v in data["repository"].values() if v]
    return found


def clean(body):
    text = re.sub(r"<!--.*?-->", "", body or "", flags=re.DOTALL)
    text = text.split("INSTALLED VERSIONS")[0]
    lines = [ln for ln in text.splitlines()
             if not ln.lstrip().startswith(("- [", "#", "<details", "<summary", "</"))]
    return REF_RE.sub("", "\n".join(lines)).strip()[:3000]


def record(issue):
    return {"title": REF_RE.sub("", issue["title"]).strip(), "text": clean(issue["body"]),
            "created": issue["createdAt"],
            "labels": [n["name"] for n in issue["labels"]["nodes"] if n["name"] != DUP_LABEL]}


def find_original(issue):
    for event in issue["timelineItems"]["nodes"]:
        if event and event.get("canonical") and event["canonical"].get("number"):
            return event["canonical"]["number"]
    for comment in reversed(issue["comments"]["nodes"]):
        match = TEXT_RE.search(comment["body"] or "")
        if match:
            return int(match.group(1))
    return None


def main():
    if not GITHUB_TOKEN:
        raise SystemExit("GITHUB_TOKEN missing in .env")
    rng = random.Random(0)

    print("Fetching duplicate issues")
    dups = search(f'repo:{REPO} is:issue label:"{DUP_LABEL}"', DUP_FIELDS, 1000)
    dup_numbers = {d["number"] for d in dups}
    links = {d["number"]: find_original(d) for d in dups}
    links = {d: o for d, o in links.items() if o and o != d and o not in dup_numbers}

    print(f"Fetching originals for {len(links)} duplicates")
    originals = {i["number"]: i for i in fetch_numbers(sorted(set(links.values())))}
    by_number = {d["number"]: d for d in dups}
    pairs = [(d, o) for d, o in links.items()
             if o in originals and originals[o]["createdAt"] < by_number[d]["createdAt"]]
    rng.shuffle(pairs)
    pairs = pairs[:MAX_PAIRS]

    print("Fetching normal issues year by year")
    normal = {}
    for year in YEARS:
        q = f'repo:{REPO} is:issue -label:"{DUP_LABEL}" created:{year}-01-01..{year}-12-31'
        for issue in search(q, FIELDS, PER_YEAR):
            normal[issue["number"]] = issue
        print(f"  {year}: {len(normal)} so far")

    used = {o for _, o in pairs} | dup_numbers
    free = sorted(n for n in normal if n not in used)
    negatives = rng.sample(free, NEGATIVES)

    issues = {n: record(i) for n, i in normal.items() if n not in dup_numbers}
    for d, o in pairs:
        issues[d] = record(by_number[d])
        issues[o] = record(originals[o])

    def split(i, total):
        return "heldout" if i < total * 0.3 else "dev"

    eval_set = {
        "repo": REPO,
        "positives": [{"query": d, "original": o, "split": split(i, len(pairs))}
                      for i, (d, o) in enumerate(pairs)],
        "negatives": [{"query": n, "split": split(i, len(negatives))}
                      for i, n in enumerate(negatives)],
    }
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    ISSUES_FILE.write_text(json.dumps(issues, ensure_ascii=False), encoding="utf-8")
    PAIRS_FILE.write_text(json.dumps(eval_set, indent=1), encoding="utf-8")

    queries = {d for d, _ in pairs} | set(negatives)
    print(f"\nPairs: {len(pairs)}  negatives: {len(negatives)}")
    print(f"Issues saved: {len(issues)}  searchable: {len(issues) - len(queries)}")


if __name__ == "__main__":
    main()