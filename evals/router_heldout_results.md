# Router results

Question file: router_heldout
Clear questions: 16/18 (88.9%)
Ambiguous questions with an acceptable route: 0/0
Unparsed replies: 0
Average tokens per routing call: 337

Confusion table for clear questions. Rows are expected, columns are predicted.

| | docs_question | past_discussions_search | out_of_scope |
|---|---|---|---|
| docs_question | 6 | 0 | 0 |
| past_discussions_search | 2 | 4 | 0 |
| out_of_scope | 0 | 0 | 6 |

Errors:
- Am I the only one seeing high memory use with many workers? (expected past_discussions_search, got docs_question)
- How did others structure large projects? (expected past_discussions_search, got docs_question)
