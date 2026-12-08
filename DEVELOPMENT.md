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

## Phase 2 Baseline Observations

- 1,732 chunks (900 docs, 832 discussions), bge-small-en-v1.5, Chroma, top-5.
- Refusal works on out-of-scope questions (France scored about 0.45 vs about 0.8 for real questions).
- Known issues: discussion chunks sometimes outrank docs, duplicate pages in top-5,
  inconsistent citation format, one answer mixed claims from different discussions.
- Problems hit: files created in a nested src/src folder, torch install was slow.

## Phase 3 Failure Analysis (baseline, 7 problem questions of 79)

- False refusals (2): correct discussion ranked 1, but model refused. Chunk likely too long or answer buried.
- Retrieval miss (1): query-parameters page missing from top-5, crowded out by path-parameter pages.
- Outdated answer (1): model used deprecated on_event from a discussion over the lifespan docs page.
- Partial answers (2): right page retrieved, answer incomplete. Needs hand check of judge strictness.
- Off-topic answer (1): out-of-scope PyTorch question answered with an unrelated Pydantic summary.