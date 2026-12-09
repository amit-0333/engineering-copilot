# Retrieval Experiments

Retrieval only, no LLM. Dev split. Fact = docs-fact questions (clean docs ground truth).
Docs group = fact plus discussion questions that link a docs page (harsh, finding the discussion counts as a miss).
Disc = discussion-only questions (leaky, reference only). Dups = average wasted slots in the top 5.

| Experiment | Fact Hit@1 | Fact Hit@5 | Fact MRR | Docs Hit@5 | Docs MRR | Disc Hit@5 | Dups | Median ms |
|---|---|---|---|---|---|---|---|---|
| Baseline (vector, 500 tokens, bge-small) | 76.5% | 94.1% | 0.849 | 58.1% | 0.41 | 100.0% | 1.66 | 65 |
| Chunk size 300 | 70.6% | 94.1% | 0.784 | 53.5% | 0.37 | 100.0% | 2.16 | 64 |
| Chunk size 800 | 70.6% | 94.1% | 0.81 | 62.8% | 0.405 | 100.0% | 1.3 | 68 |
| Fixed-size chunks 500 (no heading awareness) | 76.5% | 94.1% | 0.848 | 62.8% | 0.424 | 100.0% | 1.53 | 68 |
| Embedding all-MiniLM-L6-v2 | 47.1% | 82.4% | 0.619 | 51.2% | 0.32 | 100.0% | 1.31 | 34 |
| BM25 only | 23.5% | 70.6% | 0.383 | 46.5% | 0.229 | 100.0% | 1.05 | 23 |
| Hybrid (vector + BM25) | 58.8% | 88.2% | 0.723 | 53.5% | 0.365 | 100.0% | 1.44 | 75 |
| Hybrid + reranker | 76.5% | 100.0% | 0.848 | 58.1% | 0.411 | 100.0% | 1.39 | 1976 |
| Vector, docs only filter | 76.5% | 94.1% | 0.85 | 74.4% | 0.599 | 0.0% | 2.27 | 93 |
| Vector + docs boost 0.02 | 76.5% | 94.1% | 0.85 | 62.8% | 0.43 | 100.0% | 1.81 | 48 |
| Vector + docs boost 0.05 | 76.5% | 94.1% | 0.85 | 62.8% | 0.442 | 100.0% | 1.84 | 47 |
| Vector, max 2 chunks per page | 76.5% | 94.1% | 0.85 | 62.8% | 0.42 | 100.0% | 1.25 | 48 |
| Docs boost 0.02 + max 2 per page | 76.5% | 94.1% | 0.852 | 65.1% | 0.438 | 100.0% | 1.3 | 48 |
