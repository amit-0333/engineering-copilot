# Duplicate detection with LLM check

Split: dev. Sample: 60 duplicates, 40 non duplicates.
Original in top 5: 50/60 (the recall ceiling)
Unparsed replies: 0. Total tokens: 187185.

| Method | Precision | Recall | F1 |
|---|---|---|---|
| Embeddings, threshold 0.8 | 44.0% | 61.7% | 0.514 |
| Embeddings plus LLM check | 90.9% | 66.7% | 0.769 |
