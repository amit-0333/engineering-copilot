import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

with open("evals/results.json", encoding="utf-8") as f:
    records = json.load(f)[-1]["records"]

bad = [r for r in records
       if r["correctness"] in ("incorrect", "partial")
       or (r["category"] == "unanswerable" and not r["passed"])
       or (r["category"] == "docs-fact" and r["rank"] is None)]

print(f"{len(bad)} problem records\n")
for r in bad:
    print("=" * 70)
    print(f"ID {r['id']} | {r['category']} | correctness={r['correctness']} | "
          f"rank={r['rank']} | refused={r['refused']} | passed={r['passed']}")
    print("Q:", r["question"][:200].replace("\n", " "))
    print("A:", r["answer"][:300].replace("\n", " "))
    print("Top sources:")
    for u in r["sources"]:
        print("  ", u)