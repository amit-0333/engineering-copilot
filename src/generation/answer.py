import time
from src.config import TOP_K, REFUSAL_THRESHOLD
from src.retrieval.retriever import retrieve, default_config
from src.generation.prompts import build_messages, REFUSAL
from src.generation.citations import check_citations
from src.llm_client import generate


def best_raw_score(hits):
    """Best similarity before any docs boost, so the threshold means the same thing as in calibration."""
    return max((h.get("raw_score", h["score"]) for h in hits), default=0.0)


def should_refuse(hits, threshold=REFUSAL_THRESHOLD):
    return not hits or best_raw_score(hits) < threshold


def answer_question(question, k=TOP_K):
    start = time.time()
    hits = retrieve(question, default_config(), k)
    guard = should_refuse(hits)
    if guard:
        # Low retrieval confidence: skip the LLM and show the closest sources
        text, citation_ok, tokens_in, tokens_out = REFUSAL, True, 0, 0
    else:
        out = generate(build_messages(question, hits))
        check = check_citations(out["text"], hits)
        text = check["text"]
        citation_ok = check["ok"] and (bool(check["cited"]) or REFUSAL.lower() in text.lower())
        tokens_in, tokens_out = out["prompt_tokens"], out["completion_tokens"]
    return {
        "question": question,
        "answer": text,
        "refused_by_guard": guard,
        "citation_ok": citation_ok,
        "sources": [{"n": i, "title": h["title"], "url": h["url"], "score": h.get("raw_score", h["score"]),
                     "source_type": h["source_type"]} for i, h in enumerate(hits, start=1)],
        "prompt_tokens": tokens_in,
        "completion_tokens": tokens_out,
        "latency_s": round(time.time() - start, 2),
    }