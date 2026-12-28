# Router results

Clear questions: 27/36 (75.0%)
Ambiguous questions with an acceptable route: 6/6
Unparsed replies: 0
Average tokens per routing call: 272

Confusion table for clear questions. Rows are expected, columns are predicted.

| | docs_question | past_discussions_search | out_of_scope |
|---|---|---|---|
| docs_question | 12 | 0 | 0 |
| past_discussions_search | 9 | 3 | 0 |
| out_of_scope | 0 | 0 | 12 |

Errors:
- Has anyone else reported slow responses after upgrading FastAPI? (expected past_discussions_search, got docs_question)
- Are there earlier discussions about memory leaks with UploadFile? (expected past_discussions_search, got docs_question)
- What did other users do about CORS errors behind Nginx? (expected past_discussions_search, got docs_question)
- Did somebody already ask about using websockets with dependencies? (expected past_discussions_search, got docs_question)
- How have people in the community handled rate limiting? (expected past_discussions_search, got docs_question)
- Has this happened to others: my startup event runs twice? (expected past_discussions_search, got docs_question)
- Is there a previous discussion about streaming large CSV files? (expected past_discussions_search, got docs_question)
- What workarounds did others find for file upload together with a JSON body? (expected past_discussions_search, got docs_question)
- Were there any reports of background tasks blocking the server? (expected past_discussions_search, got docs_question)
