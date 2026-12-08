# Retrieval Experiments

Retrieval only, no LLM. Dev split. Fact = docs-fact questions (clean docs ground truth).
Docs group = fact plus discussion questions that link a docs page (harsh, finding the discussion counts as a miss).
Disc = discussion-only questions (leaky, reference only).

| Experiment | Fact Hit@1 | Fact Hit@5 | Fact MRR | Docs Hit@5 | Docs MRR | Disc Hit@5 | Median ms |
|---|---|---|---|---|---|---|---|
| Baseline (vector, 500 tokens, bge-small) | 76.5% | 94.1% | 0.849 | 58.1% | 0.41 | 100.0% | 48 |
| Chunk size 300 | 70.6% | 94.1% | 0.784 | 53.5% | 0.37 | 100.0% | 47 |
| Chunk size 800 | 70.6% | 94.1% | 0.81 | 62.8% | 0.405 | 100.0% | 46 |
| Fixed-size chunks 500 (no heading awareness) | 76.5% | 94.1% | 0.848 | 62.8% | 0.424 | 100.0% | 46 |
| Embedding all-MiniLM-L6-v2 | 47.1% | 82.4% | 0.619 | 51.2% | 0.32 | 100.0% | 25 |
| BM25 only | 23.5% | 70.6% | 0.383 | 46.5% | 0.229 | 100.0% | 22 |
| Hybrid (vector + BM25) | 58.8% | 88.2% | 0.723 | 53.5% | 0.365 | 100.0% | 86 |
| Hybrid + reranker | 76.5% | 100.0% | 0.848 | 58.1% | 0.411 | 100.0% | 1899 |
| Vector, docs only filter | 76.5% | 94.1% | 0.85 | 74.4% | 0.599 | 0.0% | 61 |
