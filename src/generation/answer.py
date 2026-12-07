import time
from src.config import TOP_K
from src.retrieval.embeddings import embed_query
from src.retrieval.vector_store import search
from src.generation.prompts import build_messages
from src.llm_client import generate


def answer_question(question, k=TOP_K):
    start = time.time()
    hits = search(embed_query(question), k)
    out = generate(build_messages(question, hits))
    return {
        "question": question,
        "answer": out["text"],
        "sources": [{"n": i, "title": h["title"], "url": h["url"], "score": h["score"],
                     "source_type": h["source_type"]} for i, h in enumerate(hits, start=1)],
        "prompt_tokens": out["prompt_tokens"],
        "completion_tokens": out["completion_tokens"],
        "latency_s": round(time.time() - start, 2),
    }