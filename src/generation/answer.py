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


def generate_answer(question, hits, llm=None):
    """Guard, LLM call and citation check for passages that are already retrieved."""
    if should_refuse(hits):
        # Low retrieval confidence: skip the LLM and show the closest sources
        return {"answer": REFUSAL, "refused_by_guard": True, "citation_ok": True,
                "prompt_tokens": 0, "completion_tokens": 0}
    out = (llm or generate)(build_messages(question, hits))
    check = check_citations(out["text"], hits)
    text = check["text"]
    return {"answer": text, "refused_by_guard": False,
            "citation_ok": check["ok"] and (bool(check["cited"]) or REFUSAL.lower() in text.lower()),
            "prompt_tokens": out["prompt_tokens"], "completion_tokens": out["completion_tokens"]}


def format_sources(hits):
    return [{"n": i, "title": h["title"], "url": h["url"], "score": h.get("raw_score", h["score"]),
             "source_type": h["source_type"]} for i, h in enumerate(hits, start=1)]


def answer_question(question, k=TOP_K):
    start = time.time()
    hits = retrieve(question, default_config(), k)
    result = generate_answer(question, hits)
    return {"question": question, **result, "sources": format_sources(hits),
            "latency_s": round(time.time() - start, 2)}