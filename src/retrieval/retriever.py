import re
from dataclasses import dataclass
import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder
from src.config import (EMBEDDING_MODEL, CHUNK_SIZE_TOKENS, RERANKER_MODEL, RERANK_CANDIDATES,
                        DOCS_BOOST, MAX_PER_URL)
from src.ingest.chunk import build_chunks
from src.retrieval.embeddings import embed_query
from src.retrieval import vector_store

TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")
_bm25 = {}
_reranker = None


@dataclass(frozen=True)
class RetrievalConfig:
    chunk_tokens: int = CHUNK_SIZE_TOKENS
    chunking: str = "heading"          # heading or fixed
    embedding_model: str = EMBEDDING_MODEL
    mode: str = "vector"               # vector, bm25 or hybrid
    reranker: bool = False
    candidates: int = RERANK_CANDIDATES
    source_filter: str = None          # None, docs or discussion
    docs_boost: float = 0.0            # bonus added to docs chunk scores, 0 means off
    max_per_url: int = 0               # max chunks from one page in the results, 0 means no limit


def tokenize(text):
    return TOKEN_RE.findall(text.lower())


def index_ready(cfg):
    if cfg.mode == "bm25":
        return True
    return vector_store.index_count(cfg.chunk_tokens, cfg.embedding_model, cfg.chunking) > 0


def get_bm25(cfg):
    key = (cfg.chunk_tokens, cfg.chunking)
    if key not in _bm25:
        chunks = build_chunks(cfg.chunk_tokens, cfg.chunking)
        _bm25[key] = (BM25Okapi([tokenize(c["text"]) for c in chunks]), chunks)
    return _bm25[key]


def vector_hits(question, cfg, n):
    where = {"source_type": cfg.source_filter} if cfg.source_filter else None
    return vector_store.search(embed_query(question, cfg.embedding_model), n,
                               cfg.chunk_tokens, cfg.embedding_model, cfg.chunking, where)


def bm25_hits(question, cfg, n):
    index, chunks = get_bm25(cfg)
    scores = index.get_scores(tokenize(question))
    hits = []
    for i in np.argsort(-scores):
        c = chunks[i]
        if cfg.source_filter and c["source_type"] != cfg.source_filter:
            continue
        hits.append({**c, "score": round(float(scores[i]), 4)})
        if len(hits) == n:
            break
    return hits


def rrf(lists, k=60):
    """Reciprocal rank fusion: merge several ranked lists into one."""
    scores, items = {}, {}
    for lst in lists:
        for rank, h in enumerate(lst, start=1):
            scores[h["chunk_id"]] = scores.get(h["chunk_id"], 0.0) + 1.0 / (k + rank)
            items[h["chunk_id"]] = h
    order = sorted(scores, key=lambda cid: -scores[cid])
    return [{**items[cid], "score": round(scores[cid], 4)} for cid in order]


def rerank(question, hits):
    global _reranker
    if _reranker is None:
        _reranker = CrossEncoder(RERANKER_MODEL, max_length=512)
    scores = _reranker.predict([(question, h["text"]) for h in hits], batch_size=8)
    order = sorted(range(len(hits)), key=lambda i: -scores[i])
    return [{**hits[i], "score": round(float(scores[i]), 4)} for i in order]
def default_config():
    """The configuration the app uses, taken from config.py."""
    return RetrievalConfig(docs_boost=DOCS_BOOST, max_per_url=MAX_PER_URL)


def apply_boost(hits, boost):
    boosted = []
    for h in hits:
        bonus = boost if h["source_type"] == "docs" else 0.0
        boosted.append({**h, "raw_score": h.get("raw_score", h["score"]),
                        "score": round(h["score"] + bonus, 4)})
    return sorted(boosted, key=lambda h: -h["score"])


def limit_per_url(hits, n):
    counts, kept = {}, []
    for h in hits:
        if counts.get(h["url"], 0) < n:
            kept.append(h)
            counts[h["url"]] = counts.get(h["url"], 0) + 1
    return kept



def retrieve(question, cfg, k=5):
    extras = cfg.docs_boost > 0 or cfg.max_per_url > 0
    pool = max(k, cfg.candidates) if (cfg.reranker or cfg.mode == "hybrid" or extras) else k
    if cfg.mode == "vector":
        hits = vector_hits(question, cfg, pool)
    elif cfg.mode == "bm25":
        hits = bm25_hits(question, cfg, pool)
    else:
        hits = rrf([vector_hits(question, cfg, pool), bm25_hits(question, cfg, pool)])[:pool]
    if cfg.reranker:
        hits = rerank(question, hits[:cfg.candidates])
    if cfg.docs_boost > 0:
        hits = apply_boost(hits, cfg.docs_boost)
    if cfg.max_per_url > 0:
        hits = limit_per_url(hits, cfg.max_per_url)
    return hits[:k]