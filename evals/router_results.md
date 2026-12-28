# Router results

Question file: router_questions
Clear questions: 34/36 (94.4%)
Ambiguous questions with an acceptable route: 6/6
Unparsed replies: 0
Average tokens per routing call: 333

Confusion table for clear questions. Rows are expected, columns are predicted.

| | docs_question | past_discussions_search | out_of_scope |
|---|---|---|---|
| docs_question | 12 | 0 | 0 |
| past_discussions_search | 2 | 10 | 0 |
| out_of_scope | 0 | 0 | 12 |

Errors:
- How have people in the community handled rate limiting? (expected past_discussions_search, got docs_question)
- Were there any reports of background tasks blocking the server? (expected past_discussions_search, got docs_question)
