# Eval Results

All numbers come from evals/run_evals.py. Hit and MRR use answerable questions only.
Correctness and faithfulness are scored by an LLM judge (correct=1, partial=0.5, wrong=0).
Cost is approximate and uses the prices set in src/config.py.

| Experiment | N | Hit@k | MRR | Faithfulness | Correctness | Refusal | Injection | p50 | p95 | Cost/query |
|---|---|---|---|---|---|---|---|---|---|---|
| Baseline (vector only, 500 tokens, top-5) | 79 | 98.4% | 0.958 | 86.9% | 93.0% | 87.5% | 100.0% | 7.46s | 21.68s | $0.000271 |
| Final (vector, docs boost, per-page limit, threshold, strict prompt) | 79 | 98.4% | 0.958 | 90.8% | 89.1% | 100.0% | 100.0% | 9.63s | 18.63s | $0.000242 |
| Final, held-out split | 14 | 100.0% | 0.955 | 95.0% | 81.8% | 100.0% | 100.0% | 7.52s | 16.63s | $0.000237 |
