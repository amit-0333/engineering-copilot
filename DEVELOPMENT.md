# Development Log

## Data Card

| Item | Value |
|---|---|
| Target project | fastapi/fastapi |
| Docs source | docs/en/docs (Markdown) plus code from docs_src |
| Doc pages after cleaning | 149 |
| Doc text size | about 1.08M characters |
| Discussions source | GitHub GraphQL API, answered discussions only |
| Answered discussions | 403 |
| Discussion date range | 2024-12-07 to 2026-12-04 |
| Excluded doc pages | release notes, contributing, management, people, external links, newsletter |
| License notes | FastAPI is MIT licensed. Discussion text is public GitHub content, used here for a learning project. |

## Phase 1 Problems and Fixes

1. Doc titles carried anchor tags like `{ #background-tasks }`. Fixed with a regex in `clean_markdown`.
2. Discussions all began with the "First Check" template checklist. Fixed by splitting the body by headings and keeping only Example Code, Description and Additional Context.
3. Leftover `_No response_` lines and OS and version lines. Removed by the same section filter.