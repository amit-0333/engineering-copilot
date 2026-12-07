import json
from src.config import PROCESSED_DIR


def load(name):
    with open(PROCESSED_DIR / name, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


docs, disc = load("docs.jsonl"), load("discussions.jsonl")
dates = sorted(d["date"] for d in disc)

print(f"Docs pages: {len(docs)}")
print(f"Answered discussions: {len(disc)}")
print(f"Discussion date range: {dates[0][:10]} to {dates[-1][:10]}")
print(f"Total docs characters: {sum(len(d['text']) for d in docs):,}")

print("\n--- DOC SAMPLE ---")
d = next(x for x in docs if "background-tasks" in x["url"])
print(d["url"], "|", d["title"])
print(d["text"][:700])

print("\n--- DISCUSSION SAMPLE ---")
x = disc[len(disc) // 2]
print(x["url"], "|", x["title"], "|", x["date"][:10])
print(x["text"][:700])