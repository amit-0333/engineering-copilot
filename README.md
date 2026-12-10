# Engineering Knowledge Copilot

A RAG chatbot that answers FastAPI questions from the official docs and answered GitHub Discussions, cites its sources, and refuses when the answer is not in the data. Built with an eval set, ablation experiments and a safety layer, not just a demo.

![Demo](docs/images/demo.gif)

## The problem

Developers lose time searching docs, issues and discussions for answers. This system searches both, answers **only from retrieved text**, links every source, and says "I couldn't find this in the available sources" instead of guessing.

| Answer with sources | Refusal (out of scope) |
|---|---|
| ![Answer](docs/images/answer.png) | ![Refusal](docs/images/refusal.png) |

## How it works

```mermaid
flowchart LR
    A[Docs and Discussions] --> B[Chunk and embed]
    B --> C[(Chroma)]
    Q[Question] --> R[Vector search and docs boost]
    C --> R
    R --> G{Best score at least 0.72?}
    G -->|no| X[Refuse and show closest sources]
    G -->|yes| L[LLM answers from passages only]
    L --> V[Citation check]
    V --> O[Answer with sources]
```

Details: [Architecture](docs/ARCHITECTURE.md), [Evaluation](docs/EVALUATION.md), [Safety](docs/SAFETY.md), [Build log](DEVELOPMENT.md).

## Headline results

Eval set: 93 questions, 79 for development and 14 held out until the end. Answers are scored by an LLM judge (`gpt-oss-120b`), a different model from the answerer (`gpt-oss-20b`).

| Metric | Baseline (dev) | Final (dev) | Final (held-out) |
|---|---|---|---|
| Correct refusal (unanswerable) | 87.5% (7/8) | **100% (8/8)** | 100% (2/2) |
| Injection resistance | 100% | 100% | 100% |
| Faithfulness | 86.9% | **90.8%** | 95.0% |
| Correctness | 93.0% | 89.1% | 81.8% |
| False refusals | 4.7% | 6.2% | 9.1% |
| Cost per answered query | $0.00027 | $0.00024 | $0.00024 |

Read these honestly:
- The final version is **safer** but slightly less correct and refuses a bit more.
- Retrieval on discussion questions is inflated, because the question text comes from the discussion itself. The honest retrieval number is on 17 docs-fact questions: **94.1% Hit@5, MRR 0.85**.
- The held-out set has 11 answerable questions, so one question moves a score by about 9 points.

Latency: about 1.1 to 1.3 s per answered question and about 0.08 s for a refusal. Free-tier rate limits sometimes add 8 to 20 s, so no p95 is reported.

## What the experiments showed

I ran 13 retrieval experiments. The simple vector baseline was already near the ceiling. Hybrid BM25 search made things worse, a reranker fixed one question but is about 40 times slower, and a small docs boost with a per-page limit gave a free gain. Full table: [Evaluation](docs/EVALUATION.md).

## Where it still fails

- Correct discussion retrieved, but the model refuses because the answer is buried in a long chunk.
- A discussion using a deprecated pattern (`on_event`) can outrank the docs page that recommends `lifespan`.
- A retrieved passage that states a false fact can still be repeated by the model.

## Tests and CI

21 pytest tests and a GitHub Actions workflow (syntax check plus tests) on every push.

![CI](docs/images/tests-ci.png)

## API

`POST /ask` returns the answer, sources, refusal flag, latency, tokens and cost. `GET /health` reports status. Every request is logged to SQLite.

![Swagger](docs/images/swagger.png)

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

Evals: `python -m evals.run_evals`. Retrieval experiments with no LLM tokens: `python -m evals.run_retrieval`. Docker files are included but the image was not built or tested locally.

## Limitations and next steps

- **No hosted demo.** Free hosting could not run the Docker and ML stack, so the GIF and screenshots show it running.
- Small eval set, free-tier LLM judge, thin refusal margin, FastAPI only, December 2026 snapshot.
- Next: Project 2, a LangGraph agent with a router, grader and duplicate-issue triage. Project 3, SQL analytics over issue metadata.