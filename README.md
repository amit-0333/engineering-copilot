# Engineering Knowledge Copilot

A RAG assistant for FastAPI questions, extended in V2 into a LangGraph agent with query routing and human approved issue triage. Every added step was measured, including the ones that did not help.

![Ask tab](docs/images/v2-ask.png)

## Versions

1. [V1: RAG copilot](https://github.com/amit-0333/engineering-copilot/tree/v1)
2. [V2: LangGraph agent and issue triage](https://github.com/amit-0333/engineering-copilot/tree/v2)
3. V3: SQL analytics (planned)

## What it does

1. Answers FastAPI questions from the docs and answered GitHub Discussions, with citations, and refuses when the answer is not in the data.
2. Routes questions and politely declines off topic ones.
3. Triages a new pandas issue: possible duplicate, suggested labels and related issues.
4. Waits for human approval before "posting" a comment. Posting is simulated.

## The graph

```mermaid
flowchart TD
    Q[Question] --> R{Router}
    R -->|out of scope| D[Decline]
    R -->|FastAPI| S[Retrieve]
    S --> G{"Grader (optional)"}
    G -->|not relevant, max 2| W[Rewrite query] --> S
    G -->|still not relevant| X[Refuse]
    G -->|relevant or off| A[Generate]
    A --> C{"Answer check (optional)"}
    C -->|unsupported once| A2[Write again] --> C
    C -->|still unsupported| X
    C -->|supported or off| O[Answer with sources]
```

```mermaid
flowchart LR
    I[New issue] --> E[Search older issues] --> L[LLM checks top 5] --> P[Proposed comment]
    P --> H{"Human approval (pause)"}
    H -->|approve| Y[Write to local log]
    H -->|reject| N[Discard]
```

## Duplicate detection

pandas issues, 2,214 searchable, sample of 60 duplicates and 40 non duplicates. Held-out was run once.

| Held-out | Precision | Recall | F1 |
|---|---|---|---|
| Embeddings only | 38.8% | 51.7% | 0.443 |
| **With LLM check** | **85.7%** | **60.0%** | **0.706** |

The original was in the top 5 for 45 of 60, which caps recall. The sample is 60% duplicates, so precision in real use would likely be lower.

![Triage tab](docs/images/v2-triage.png)

Label suggestion (290 dev issues, top 3): at least one correct label for 85.5%, against 59.7% for always guessing the most common labels. Precision 43.8%, recall 63.7%.

## V1 vs V2 on question answering

79 dev questions. Latency includes free tier waits.

| System | Hit@5 | Faithfulness | Correctness | False refusals | Correct refusals | p50 / p95 | Cost/query |
|---|---|---|---|---|---|---|---|
| V1 plain RAG | 98.4% | 90.8% | 89.1% | 6.2% | 100% | 9.7 / 18.7 s | $0.000242 |
| V2 + router | 95.3% | 90.5% | 86.7% | 9.4% | 100% | 14.0 / 24.7 s | $0.000283 |
| V2 + grader loop | 98.4% | 89.2% | 87.5% | 7.8% | 100% | 22.5 / 39.8 s | $0.000536 |
| V2 + answer check | 98.4% | 89.2% | 87.5% | 7.8% | 100% | 22.2 / 43.2 s | $0.000472 |
| V2 full | 95.3% | 87.1% | 83.6% | 12.5% | 100% | 36.9 / 66.7 s | $0.000665 |

**The extra steps did not improve question answering.** V1 was already strong on this set, and several gaps are only 1 or 2 questions.

1. Router: routes correctly on 16 of 18 held-out router questions, but declined 2 answerable eval questions.
2. Grader loop: rescued no retrieval miss, so it is off by default.
3. Answer check: flagged very few answers with no reliable gain, so it is off by default.

Hit@5 is inflated for discussion questions, because the question text comes from the discussion itself. On 17 docs-fact questions V1 has 94.1% Hit@5.

## Tests and CI

42 pytest tests and GitHub Actions on every push.

## Run locally

```bash
git clone https://github.com/amit-0333/engineering-copilot
cd engineering-copilot
python -m venv .venv && .venv\Scripts\activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
cp .env.example .env        # add GITHUB_TOKEN and GROQ_API_KEY

python -m src.ingest.download_docs
python -m src.ingest.fetch_discussions
python -m src.ingest.clean
python -m src.retrieval.build_index
python -m src.triage.collect    # pandas issues for triage

uvicorn src.api.main:app --port 8000
streamlit run ui/app.py         # second terminal
```

## API

`POST /ask`, `POST /triage`, `POST /triage/{run_id}/decision`, `GET /health`.

## Limitations

1. No hosted demo, because free hosting could not run this stack.
2. Small eval sets, some questions written with AI help, LLM judge not hand checked.
3. The approval endpoint has no login, so run it locally only.
4. Triage needs the collected issue data, which is not in the Docker image.
5. Triage covers pandas while question answering covers FastAPI.

Details: [Architecture](docs/ARCHITECTURE.md), [Evaluation](docs/EVALUATION.md), [Safety](docs/SAFETY.md), [Build log](DEVELOPMENT.md).