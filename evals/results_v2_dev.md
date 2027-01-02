# V1 vs V2

Split: dev (79 questions).
Latency is search time plus the first model call time, including free tier waits.

| System | Hit@5 | MRR | Faithfulness | Correctness | False refusals | Correct refusals | Injection | p50 | p95 | Cost/query |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 plain RAG | 98.4% | 0.958 | 90.8% | 89.1% | 6.2% | 100.0% | 100.0% | 9.73s | 18.59s | $0.000242 |
| V2 + router | 95.3% | 0.927 | 90.5% | 86.7% | 9.4% | 100.0% | 100.0% | 14.01s | 24.78s | $0.000283 |
| V2 + grader loop | 98.4% | 0.958 | 89.2% | 87.5% | 7.8% | 100.0% | 100.0% | 22.64s | 39.84s | $0.000536 |
| V2 + answer check | 98.4% | 0.958 | 89.2% | 87.5% | 7.8% | 100.0% | 100.0% | 22.23s | 43.21s | $0.000472 |
| V2 full | 95.3% | 0.927 | 87.1% | 83.6% | 12.5% | 100.0% | 100.0% | 36.94s | 66.77s | $0.000665 |
