# Duplicate detection with LLM check

Split: heldout. Sample: 60 duplicates, 40 non duplicates.
Original in top 5: 45/60 (the recall ceiling)
Unparsed replies: 0. Total tokens: 174651.

| Method | Precision | Recall | F1 |
|---|---|---|---|
| Embeddings, threshold 0.8 | 38.8% | 51.7% | 0.443 |
| Embeddings plus LLM check | 85.7% | 60.0% | 0.706 |
