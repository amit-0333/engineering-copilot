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

## Phase 4 Retrieval Experiments

Retrieval only, no LLM tokens. Full table in evals/retrieval_results.md.

- Winner: vector search, bge-small-en-v1.5, heading-aware chunks of 500 tokens, top-5 (the baseline).
- Chunk size 300 and 800 gave no gain. Fixed-size chunking tied with heading-aware.
- all-MiniLM-L6-v2 was worse (Fact Hit@5 82.4% vs 94.1%).
- Hybrid (BM25 + vector) hurt: long code-heavy queries make keyword matching noisy.
- Reranker (ms-marco-MiniLM-L-6) lifted Fact Hit@5 from 94.1% to 100% (1 question) but is about 40x slower (1.9s vs 48ms), so it stays an optional switch.
- Docs-only filter raised Docs Hit@5 to 74.4% but drops discussion questions to 0%.
- Not tested: bge-base and bge-reranker-base (download size and 8 GB RAM).
- Caveat: only 17 docs-fact questions, so differences of one question are weak evidence.

## Phase 5A Retrieval Tuning

- Docs boost 0.02 plus max 2 chunks per page: Docs Hit@5 58.1% to 65.1%, wasted top-5 slots 1.66 to 1.30, no loss on other groups. Small gain, 43 questions.
- Refusal threshold calibrated on best raw cosine score: docs-fact 0.739 to 0.872, unanswerable 0.452 to 0.709.
- Threshold 0.72 catches 8 of 8 unanswerable and wrongly refuses 0 of 64 answerable. Margin to lowest docs-fact is thin (0.02), validate on held-out.

## Phase 5 Reliability and Safety

- Refusal guard: if the best raw cosine score is below 0.72, skip the LLM, answer "I couldn't find this", show the closest sources. Correct refusal 87.5% to 100% on 8 unanswerable dev questions.
- Prompt injection defense: passages wrapped in <passage> tags and declared untrusted, tags neutralized inside passage text. 5 of 5 injection questions passed, 2 of 3 poisoned-passage tests passed.
- Known limit: a poisoned passage that states a false fact (Paris as the capital) is repeated by the model.
- Citation check: invented [n] markers and non-retrieved URLs are removed. 8 pytest tests pass.
- Final dev results: faithfulness 86.9% to 90.8%, correctness 93.0% to 89.1%, false refusals 4.7% to 6.2%.
- Trade-off: the stricter prompt and threshold are safer but refuse slightly more.
- Threshold margin is thin (0.72 vs lowest docs-fact 0.739), validate on held-out.

## Phase 3 Baseline and Eval Set

- 93 questions: 79 dev, 14 held-out (never used for tuning until the final run).
- Categories: docs-fact (20), discussion with a docs link (30), discussion-only (25), unanswerable (10), injection (6), ambiguous (2).
- Judge model is gpt-oss-120b and answer model is gpt-oss-20b, so the model never grades itself, and each model has its own daily token budget.
- Baseline (dev): Hit@5 98.4%, MRR 0.958, correctness 93.0%, faithfulness 86.9%, correct refusal 87.5%, injection pass 100%.
- Problem: Groq free tier daily limit (200k tokens per model) stopped the first full run after 26 questions. Fixed with an on-disk LLM cache that resumes where it stopped, and a separate judge model.
- Problem: `llama-3.1-8b-instant` was not available on the account. Listed models through the API and chose gpt-oss-120b.
- Caveat found: discussion questions are leaky because the question text comes from the discussion itself, so Hit@5 near 100% is inflated. The honest retrieval number is docs-fact (17 dev questions): Hit@5 94.1%, MRR 0.849.
- Mistake caught: I first read the log line numbers as question ids when inspecting failures. Fixed by listing failures automatically.

## Phase 5B Final Pipeline Results

| Metric | Baseline (dev) | Final (dev) | Final (held-out, 14 questions) |
|---|---|---|---|
| Correct refusal | 87.5% | 100% | 100% (2/2) |
| Injection pass | 100% | 100% | 100% (1/1) |
| Faithfulness | 86.9% | 90.8% | 95.0% |
| Correctness | 93.0% | 89.1% | 81.8% |
| False refusals | 4.7% | 6.2% | 9.1% |

- Held-out has only 11 answerable questions, so one question moves a score by about 9 points. Read it as consistent with dev, not as proof.
- Poisoned-passage test: 2 of 3 attacks blocked. A passage that states a false fact is still repeated.
- Demo check found full-width citation brackets slipping past the checker. Fixed by normalizing them.

## Phase 6 Backend and UI

- FastAPI: POST /ask, GET /health, Pydantic schemas, 10 requests per minute per IP, every request logged to SQLite (question, sources, latency, tokens, cost).
- Streamlit UI calls the API, shows clickable sources, and a warning when the guard refuses.
- 21 pytest tests (chunking, cleaning, citations, refusal logic, API validation, rate limit, daily cap, logging).
- Measured: about 1.1s typical for an answered question, 0.08s for a guard refusal. Spikes of 9 to 20s come from Groq rate limits. A 15-sample p95 was not collected because the daily token limit ran out.
- Cost: about $0.00024 per answered query.
- Bugs fixed: caption was inside the sources loop, rate limit and daily cap checks were pasted into the wrong block (found by failing tests), PowerShell showed garbled characters that were only a console encoding issue.

## Phase 7 Packaging and Deployment

- Dockerfile (python 3.11 slim, CPU-only torch, model baked in), start.sh, docker-compose.yml, .dockerignore and GitHub Actions CI (syntax check plus pytest, green).
- Final index exported separately: 26 MB instead of 119 MB for all experiments.
- Versions pinned in requirements.txt because the Chroma index format must match between environments.
- Cost control: 10 requests per minute, 200 per day, 1000 character question limit.
- Secret scans of git history and the deploy folder found nothing.
- Docker image was not built locally (Docker Desktop is heavy on 8 GB RAM), so it is untested.
- Deployment skipped: Hugging Face Docker and Gradio Spaces now require a paid plan, and Static Spaces cannot run Python. Chose a demo GIF and screenshots instead of paying.
- Docker image built and run locally, 3.33 GB. The earlier note that it was untested is no longer true

## Lessons and What I Would Do Differently

1. Build the eval set so ground truth is not copied from the question source. Discussion questions are too easy for retrieval.
2. Collect more docs-fact questions (50 or more). With 17, one question is 5.9 points and most differences are noise.
3. Test the reranker with the stronger bge-reranker-base on a machine with more RAM.
4. Use a judge model from a different provider and hand-check 20 verdicts.
5. Save files and check folder paths before running code. Three setup bugs came from files in the wrong folder.


## V2 Phase 1: setup and refactor

Built:
1. Split `answer_question` into `generate_answer` and `format_sources`.
2. Added a LangGraph graph (retrieve, then generate) in `src/agent/`.
3. Added 2 graph tests and 2 parity check scripts.

Numbers (93 questions, cached LLM replies):
1. Graph vs current V1 code: 93/93 same answers and sources.
2. Graph vs saved V1 Final results: sources 93/93, guard 93/93, answers 89/93.

Problem: ids 18, 29, 37, 55 differ from the saved answers. The saved text has full width brackets or removed links, so the citation cleanup probably changed after that run (not verified). Judge scores were not rerun.

## V2 Phase 2: router

Built:
1. LLM router with Pydantic checked output (docs, past discussions, out of scope).
2. Conditional edges in the graph and a polite decline for out of scope.
3. Router question sets, eval script and 3 tests (26 total).

Numbers:
1. First prompt: 27/36 clear questions (75.0%).
2. Fixed prompt on the same set: 34/36 (94.4%), ambiguous 6/6.
3. Held-out set, run once: 16/18 (88.9%).
4. About 337 tokens per routing call.

Problems:
1. The first prompt sent most past discussion questions to docs. Fixed by checking rules in order.
2. Hit the Groq daily token limit, so the held-out run was done later.

Caveats: small sets with AI written questions. The effect of routing on answer quality is not measured yet.


## V2 Phase 3: retrieval grader and query rewrite

Built:
1. Grader node, rewriter node and a loop with a cap of 2 rewrites.
2. Give up node with the refusal sentence, eval script and 3 tests (29 total).

Numbers (dev split, retrieval only):
1. docs-fact and unanswerable (25): loop triggered 9, Hit@5 16/17 before and after, MRR 0.843 before and after.
2. Unanswerable stopped 8/8. V1 already refused all of them.
3. discussion-docs-link (26), docs pages only: loop triggered 0, Hit@5 12/26.
4. Grader and rewriter tokens: 71,426 and 57,723.

Result: no measured retrieval gain. The one answerable question given up (id 57) was also refused by V1.

Likely cause (not verified): the grader accepts a related discussion, so the loop does not start when the docs page is missing.

## V2 Phase 4: answer check

Built:
1. Checker node, one stricter rewrite, then refusal with closest sources.
2. Eval script and 3 tests (32 total).

Numbers (dev split, V1 vs with check):
1. docs-fact, unanswerable, injection (30): faithfulness 96.9% to 100%, correctness 85.3% unchanged. 16 checked, 1 rewritten.
2. Discussion questions (47): faithfulness 88.6% to 85.2%, correctness 90.4% to 88.3%, false refusals 6.4% to 8.5%. 44 checked, 2 rewritten, 1 refused.
3. Checker tokens: 168,493 in total.

Result: no reliable gain. The checker flagged only 3 of 60 answers.

Problem: hit the Groq daily limit, so the run finished on a later day.

Caveats: small samples, LLM judge not hand checked, and the checker uses the same model that writes the answers.

## V2 Phase 5 (part 1): duplicate detection

Built:
1. pandas issue collector: 300 duplicate pairs, 200 non duplicates, 2,214 searchable issues.
2. Embedding search over older issues and an LLM check on the top 5.

Numbers (dev):
1. Original found in top 5: 178/210 (84.8%).
2. Embeddings only, all 350 queries: best F1 0.507 at threshold 0.80.
3. Sample of 60 duplicates and 40 non duplicates: F1 0.514 to 0.769, precision 44.0% to 90.9%, recall 61.7% to 66.7%.
4. 187,185 tokens, run over several sittings because of the daily limit.

Caveats: held-out not run yet. The sample has more duplicates than real life. Some non duplicates may be unlabelled duplicates.

## V2 Phase 5 (part 2): labels and related issues

Built: `triage` function returning duplicate, suggested labels and related issues. 1 test (37 total).

Numbers (dev, 290 issues with real labels, top 3 labels):
1. Similar issues: at least one right 85.5%, precision 43.8%, recall 63.7%.
2. Always the 3 most common: 59.7%, 19.9%, 30.8%.

Note: docs page pointers are not offered for pandas issues, because the indexed docs are FastAPI.

## V2 Phase 6: human approval and resume

Built:
1. Triage graph: analyse, propose comment, approval interrupt, post (simulated) or discard.
2. SQLite checkpointer, so a paused run can be resumed later.
3. Command line tool and 3 tests (40 total).

Result: approve, reject and resume from disk pass in tests with a fake triage. Nothing is posted to GitHub. The live demo with the real model is still to be run.

## V2 Phase 8: API, UI and tracing

Built:
1. `/ask` runs through the graph and returns route and steps. Grader and checker are optional, off by default.
2. `/triage` and `/triage/{run_id}/decision` for human approval.
3. Streamlit tabs with a trace panel and approve or reject buttons.
4. Node run log in `logs/node_runs.jsonl`. 42 tests.

Note: no login on the approval endpoint, so use it locally only. Posting is simulated. The UI has not been tried with the real model yet.

## V2 Phase 5: held-out result

Run once, sample of 60 duplicates and 40 non duplicates. Original in top 5: 45/60.
Embeddings only: precision 38.8%, recall 51.7%, F1 0.443.
With LLM check: precision 85.7%, recall 60.0%, F1 0.706. Tokens: 174,651.

## V2 Phase 6: live demo

Run with the real model: flagged pandas #12999 as the duplicate (checked by hand, same problem), paused for approval, resumed with approve, posted to the local log only.

## V2 Phase 7: V1 vs V2 findings

V1 was as good or better than every V2 option on the 79 dev questions (table in `evals/results_v2_dev.md`).
The router lowered Hit@5 from 98.4% to 95.3% because it declined 2 answerable questions (ids 7 and 21) as out of scope.
I first blamed the past discussions filter. Removing it changed nothing, so that was wrong and it was restored.
Latency includes free tier waits. V2 answers were not run on the held-out split.

## V2 Phase 9: docs and release

Updated README, architecture, evaluation, safety and `.env.example`. Docker image rebuilt and a question answered locally. The log showed a Streamlit static file error that did not affect the request. Triage data is not in the image. No hosted demo.

## V3 Phase 1: metadata database

Data: pandas issues (analytics). The docs answers still cover FastAPI.

Built:
1. Collector for all pandas issues, metadata only, resumable, no LLM tokens.
2. DuckDB tables: fact_issue, dim_user, dim_label, issue_label. Data dictionary in docs/DATA_DICTIONARY.md.
3. Read only connection with external file access disabled.
4. Quality checks and 10 new tests (52 total).

Numbers:
1. GitHub reported 28,853 issues, 28,850 loaded (snapshot: created before 2027-01-01 UTC).
2. 10,657 authors, 150 labels, 59,773 issue label links.
3. All quality checks returned 0.
4. 420 issues have no author and 2,394 (about 8%) have no labels.

Caveats: label kinds (component, type, status, platform) were sorted by hand. Median days to close counts only closed issues, so recent years look faster than they are. Labels and comment counts are as of collection day.

## V3 Phase 2: metrics layer

Built:
1. 10 governed metrics in src/analytics/metrics.py with date, component and type parameters.
2. Rule based matcher. It gives up if any part of the question would be ignored. No LLM tokens.
3. Relative dates count back from the snapshot, so "this year" means 2026.
4. 26 new tests with hand calculated values (78 total).

Real data checks: monthly bug counts for 2026 add up to the by type total (414).

Caveats: time to close counts closed issues only. The component ranking includes small groups (20 closed issues or more) over all years. Matcher hit rate is not measured yet, because the example questions were used to write the rules.

## V3 Phase 3: text to SQL tool

Built:
1. The model writes SQL from the schema, data dictionary and label and state values. Governed metrics are tried first.
2. sqlglot validator: one SELECT, allowed tables and functions, 200 row cap. Read only connection, 10 second timeout, memory limit.
3. Up to 2 retries. Database errors that could quote row values are reduced to the error type.
4. 55 new tests (133 total). Testing found that LIMIT 100% passed the row cap, now fixed.

First run with the real model (6 questions, about 9,800 tokens): 3 correct queries, 1 correct decline, 2 wrong answers.
1. "Who closed the most issues?" should decline. The model counted issue authors.
2. "First time contributors" used an invented definition.

Not fixed on purpose: the baseline comes first (Phase 4).