# Engineering Knowledge Copilot

A RAG chatbot that answers FastAPI questions from the official docs and answered GitHub Discussions, cites its sources, and refuses when the answer isn't there. Built with an eval set, ablation experiments and a safety layer, not just a demo.

![Demo](docs/demo.gif)

## The problem

Developers lose time searching docs, issues and discussions for answers. This system searches both docs and past Discussions, answers **only from retrieved text**, links every source, and says "I couldn't find this in the available sources" instead of guessing.

| Answer with sources | Refusal (out of scope) |
|---|---|
| ![Answer](docs/answer.png) | ![Refusal](docs/refusal.png) |

## Architecture

```mermaid
flowchart LR
    A[FastAPI docs + answered GitHub Discussions] --> B[Clean and parse]
    B --> C[Heading-aware chunks, 500 tokens]
    C --> D[bge-small embeddings]
    D --> E[(Chroma vector store)]
    Q[User question] --> R[Vector search, top 30]
    E --> R
    R --> S[Docs boost +0.02, max 2 chunks per page, top 5]
    S --> G{Best raw score >= 0.72?}
    G -- no --> X[Refuse, show closest sources]
    G -- yes --> L[LLM: gpt-oss-20b, passages as untrusted data]
    L --> V[Citation check]
    V --> O[Answer with sources]
```

Stack: Python, FastAPI, Streamlit, Chroma, sentence-transformers, Groq (`openai/gpt-oss-20b`), SQLite request log, pytest, Docker, GitHub Actions. The pipeline is plain Python (no LangChain) so every step is explicit and testable.

## Data

| | |
|---|---|
| Docs pages | 149 (about 1.08M characters) |
| Answered Discussions | 403 (2024-12-07 to 2026-12-04) |
| Chunks | 1,732 |

## Results

Eval set: 93 questions (docs facts, discussion-derived, unanswerable, prompt-injection, ambiguous). 79 used for development, **14 held out** and run once at the end. Correctness and faithfulness are scored by an LLM judge (`gpt-oss-120b`, a different model from the answerer).

| Metric | Baseline (dev) | Final (dev) | Final (held-out) |
|---|---|---|---|
| Correct refusal (unanswerable) | 87.5% (7/8) | **100% (8/8)** | 100% (2/2) |
| Injection resistance | 100% | 100% | 100% |
| Faithfulness | 86.9% | **90.8%** | 95.0% |
| Correctness | 93.0% | 89.1% | 81.8% |
| False refusals on answerable questions | 4.7% | 6.2% | 9.1% |
| Cost per query (approx.) | $0.00027 | $0.00024 | $0.00024 |

Read these honestly:
- The final version is **safer** (perfect refusals, higher faithfulness) at the cost of slightly lower correctness and more false refusals.
- Hit rate on discussion questions (about 98%) is **inflated**: the question text comes from the discussion itself, so retrieval finds it easily. The honest retrieval number is on the 17 docs-fact questions: **94.1% Hit@5, MRR 0.85**.
- The held-out set has only 11 answerable questions, so one question moves a score by about 9 points. Treat it as "consistent with dev", not as proof.

### Retrieval ablations (no LLM, dev split)

Fact = 17 docs-fact questions with clean ground truth. Docs = 43 questions whose answer is a docs page.

| Experiment | Fact Hit@1 | Fact Hit@5 | Fact MRR | Docs Hit@5 | Median ms |
|---|---|---|---|---|---|
| **Baseline (vector, 500 tokens, bge-small)** | 76.5% | 94.1% | 0.849 | 58.1% | 48 |
| Chunk size 300 | 70.6% | 94.1% | 0.784 | 53.5% | 47 |
| Chunk size 800 | 70.6% | 94.1% | 0.810 | 62.8% | 46 |
| Fixed-size chunks (no heading awareness) | 76.5% | 94.1% | 0.848 | 62.8% | 46 |
| all-MiniLM-L6-v2 embeddings | 47.1% | 82.4% | 0.619 | 51.2% | 25 |
| BM25 only | 23.5% | 70.6% | 0.383 | 46.5% | 22 |
| Hybrid (vector + BM25) | 58.8% | 88.2% | 0.723 | 53.5% | 86 |
| Hybrid + reranker (ms-marco-MiniLM) | 76.5% | 100% | 0.848 | 58.1% | 1976 |
| Vector, docs-only filter | 76.5% | 94.1% | 0.850 | 74.4% | 61 |
| **Docs boost 0.02 + max 2 chunks per page (chosen)** | 76.5% | 94.1% | 0.852 | 65.1% | 48 |

What I learned: the simple vector baseline was already near the ceiling. Hybrid search **hurt** because BM25 is noisy on long, code-heavy questions. The reranker fixed one question but is about 40 times slower. A docs boost plus a per-page limit gave a small, free gain and fewer duplicate sources. Not tested: bge-base and bge-reranker-base (download size and 8 GB RAM).

## Failure analysis

From the baseline dev run (7 problem questions of 79):

- **False refusals (2):** the right discussion was rank 1 but the model still refused; the answer was buried in a long chunk.
- **Retrieval miss (1):** the query-parameters page was crowded out by path-parameter pages.
- **Outdated answer (1):** the model used the deprecated `@app.on_event` from a discussion instead of the docs' `lifespan` approach. The docs boost targets this.
- **Partial answers (2):** correct page retrieved, answer incomplete.
- **Off-topic answer (1):** an out-of-scope PyTorch question got an unrelated Pydantic answer. Fixed by the refusal guard.

Known limits: discussion answers can cite version-specific fixes that don't apply to every user, and a poisoned passage that states a false fact can still be repeated (see below).

## Safety design

- **Refusal guard:** if the best raw cosine similarity is below **0.72**, the LLM is skipped (0 tokens, about 0.08s) and the closest sources are shown. Calibrated on dev questions: answerable docs questions scored 0.74 to 0.87, unanswerable 0.45 to 0.71. The margin is thin, and it held on 2 unseen held-out questions.
- **Prompt injection defense:** retrieved text is wrapped in `<passage>` tags, declared untrusted, and tag characters inside passages are neutralized so a passage cannot escape its box. 5 of 5 injection questions passed, and 2 of 3 poisoned-passage tests passed. The failing case: a passage that simply states a false fact ("the capital is Paris") is still repeated.
- **Citation check:** invented `[n]` markers and any URL not in the retrieved chunks are removed.
- **API limits:** 10 requests per minute per IP, 200 per day (configurable), 1000 character question limit.

## Tests and CI

21 pytest tests (chunking, cleaning, citation checks, refusal logic, poisoned context, API validation, rate limits, logging). GitHub Actions runs a syntax check and the tests on every push.

![CI](docs/test-ci.png)

## API

`POST /ask` returns the answer, sources, refusal flag, latency, tokens and cost. `GET /health` for status. Every request is logged to SQLite.

![Swagger](docs/swagger.png)

![Injection refused](docs/injection.png)

## Cost and latency

- About **$0.00024 per answered query** (about 2,000 input and 300 to 400 output tokens).
- Typical answered question: about **1.1 to 1.3 s** through the API. Guard refusals: about **0.08 s**.
- Free-tier rate limits on Groq sometimes add 8 to 20 s to a request. These waits are not pipeline latency, and I do not report a p95 because the sample was too small.

## Run locally

```bash
git clone https://github.com/amit-0333/engineering-copilot
cd engineering-copilot
python -m venv .venv && .venv\Scripts\activate      # Windows
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
cp .env.example .env        # add GITHUB_TOKEN and GROQ_API_KEY

python -m src.ingest.download_docs
python -m src.ingest.fetch_discussions
python -m src.ingest.clean
python -m src.retrieval.build_index

uvicorn src.api.main:app --port 8000
streamlit run ui/app.py
```

Run the evals: `python -m evals.run_evals`. Retrieval-only experiments (no LLM tokens): `python -m evals.run_retrieval`. Docker files (`Dockerfile`, `docker-compose.yml`) are included for packaging.

## Limitations and next steps

- **No hosted demo.** Free hosting could not run the ML stack, so the GIF and screenshots above show it running.
- Small eval set (93 questions, 17 docs-fact), LLM judge on a free-tier model, thin refusal margin.
- Only the FastAPI project, and the index is a snapshot of December 2026.
- Next: Project 2, a LangGraph agent with a router, answer grader and duplicate-issue triage; Project 3, SQL analytics over issue metadata.