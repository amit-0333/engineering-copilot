import json
import math
import random
import sys
import time
from statistics import mean
from src.config import ROOT
from src.generation.answer import answer_question

N = 15
PAUSE_S = 3  # pause between questions to stay under free tier limits, not counted in latency
ANSWERABLE = {"discussion-docs-link", "discussion-only", "docs-fact"}


def percentile(values, p):
    values = sorted(values)
    return values[min(len(values) - 1, math.ceil(p * len(values)) - 1)]


sys.stdout.reconfigure(encoding="utf-8")
questions = [q for q in json.loads((ROOT / "evals" / "questions.json").read_text(encoding="utf-8"))
             if q["split"] == "dev" and q["category"] in ANSWERABLE]
sample = random.Random(1).sample(questions, N)

latencies, guards = [], 0
for i, q in enumerate(sample, start=1):
    r = answer_question(q["question"])
    latencies.append(r["latency_s"])
    guards += r["refused_by_guard"]
    print(f"[{i}/{N}] {r['latency_s']}s tokens {r['prompt_tokens']}/{r['completion_tokens']}")
    time.sleep(PAUSE_S)

print(f"\nn={N} p50={percentile(latencies, 0.5)}s p95={percentile(latencies, 0.95)}s "
      f"mean={round(mean(latencies), 2)}s guard refusals={guards}")