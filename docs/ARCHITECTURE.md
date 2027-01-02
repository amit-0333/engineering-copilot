# Architecture

## Pipeline

```mermaid
flowchart TB
    subgraph Ingest
        D1[Docs markdown] --> CL[Clean]
        D2[Answered Discussions via GraphQL] --> CL
        CL --> CH[Heading-aware chunks, 500 tokens]
        CH --> EM[bge-small embeddings]
        EM --> DB[(Chroma, cosine)]
    end
    subgraph Query
        Q[Question] --> QE[Embed query]
        QE --> VS[Vector search, top 30]
        DB --> VS
        VS --> BO[Docs boost 0.02]
        BO --> LM[Max 2 chunks per page]
        LM --> T5[Top 5]
        T5 --> GD{Best raw score at least 0.72?}
        GD -->|no| RF[Refuse, 0 tokens]
        GD -->|yes| LLM[LLM with untrusted passages]
        LLM --> CC[Citation check]
        CC --> AN[Answer and sources]
    end
```

## Components and why

| Step | Choice | Reason |
|---|---|---|
| Sources | FastAPI docs plus answered Discussions | Docs give the official answer, Discussions give real questions and edge cases |
| Cleaning | Strip heading anchors, drop the question template, inline code from `docs_src` | Template text and anchors added noise to every chunk |
| Chunking | Heading-aware, about 500 tokens, 10 percent overlap, code blocks never split | Keeps examples whole. Tied with fixed-size chunking on facts, so it is kept for code integrity |
| Embeddings | `BAAI/bge-small-en-v1.5` | Best of the models tested, small enough for 8 GB RAM |
| Vector store | Chroma, cosine | Local, free, persistent |
| Retrieval | Vector only | Hybrid and BM25 scored worse in the ablations |
| Re-ranking | Docs boost 0.02, max 2 chunks per page | Small gain, fewer duplicate sources, prefers current docs over old discussions |
| Refusal guard | Raw cosine below 0.72 skips the LLM | Calibrated on dev questions, saves tokens and blocks off-topic answers |
| LLM | `openai/gpt-oss-20b` on Groq, temperature 0 | Free tier, swappable through `src/llm_client.py` |
| Citation check | Remove invented `[n]` markers and non-retrieved URLs | No invented links |
| API | FastAPI with Pydantic, rate limit, daily cap, SQLite log | Production habits at small scale |
| UI | Streamlit | Minimal page that calls the API |

The pipeline is plain Python rather than LangChain, so every step is explicit and testable.

## Settings in one place (`src/config.py`)

| Setting | Value |
|---|---|
| Chunk size and overlap | 500 and 50 tokens (4 characters per token estimate) |
| Embedding model | `BAAI/bge-small-en-v1.5` |
| Top k shown to the LLM | 5 (30 candidates before boost and limit) |
| Docs boost, max chunks per page | 0.02, 2 |
| Refusal threshold | 0.72 on raw cosine |
| LLM and judge | `gpt-oss-20b`, `gpt-oss-120b` |
| Rate limit, daily cap | 10 per minute per IP, 200 per day |

## Data flow for one request

**Answered:** question, embed, search 30, boost and per-page limit, keep 5, best raw score at least 0.72, build prompt with passages in `<passage>` tags, LLM call, citation check, log to SQLite, return answer with sources.

**Refused:** same steps up to the guard. Best raw score is below 0.72, so no LLM call. Response is the refusal sentence plus the closest sources, about 0.08 s and 0 tokens.

## Folder map

```
src/ingest/       download, fetch, clean, chunk
src/retrieval/    embeddings, vector store, retriever, index builder, export
src/generation/   prompts, citations, answer pipeline
src/api/          FastAPI app, schemas, rate limit, SQLite logging
src/llm_client.py LLM wrapper with retry and daily limit handling
evals/            eval set builder, runners, cache, threshold calibration
ui/app.py         Streamlit page
tests/            21 pytest tests
```

## Deployment files

`Dockerfile`, `start.sh`, `docker-compose.yml` and a GitHub Actions workflow exist. The image runs the API internally and Streamlit on port 7860, with only the final index shipped (26 MB instead of 119 MB). The image was not built locally and no public deployment exists.


## V2 graph

1. `src/agent/graph.py`: router, retrieve, grader, rewriter, generate, checker. Grader and checker are optional.
2. `src/agent/triage_graph.py`: analyse, propose, approval interrupt, post or discard. State is saved in `logs/checkpoints.db`.
3. `src/triage/`: collect pandas issues, embedding search, LLM duplicate check, label votes.
4. Node runs are logged to `logs/node_runs.jsonl`.