import re
import chromadb
from src.config import CHROMA_DIR, EMBEDDING_MODEL, CHUNK_SIZE_TOKENS

_client = None


def get_client():
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return _client


def collection_name(chunk_tokens=CHUNK_SIZE_TOKENS, model=EMBEDDING_MODEL, chunking="heading"):
    # One collection per setting, so experiments never overwrite each other
    slug = re.sub(r"[^a-zA-Z0-9]", "", model.split("/")[-1])
    suffix = "" if chunking == "heading" else f"_{chunking}"
    return f"fastapi_c{chunk_tokens}_{slug}{suffix}"


def get_collection(chunk_tokens=CHUNK_SIZE_TOKENS, model=EMBEDDING_MODEL, chunking="heading"):
    return get_client().get_or_create_collection(
        name=collection_name(chunk_tokens, model, chunking), metadata={"hnsw:space": "cosine"})


def index_count(chunk_tokens=CHUNK_SIZE_TOKENS, model=EMBEDDING_MODEL, chunking="heading"):
    """Number of chunks in an index, or 0 if it was never built (does not create it)."""
    try:
        return get_client().get_collection(collection_name(chunk_tokens, model, chunking)).count()
    except Exception:
        return 0


def search(query_embedding, k, chunk_tokens=CHUNK_SIZE_TOKENS, model=EMBEDDING_MODEL,
           chunking="heading", where=None):
    col = get_collection(chunk_tokens, model, chunking)
    res = col.query(query_embeddings=[query_embedding], n_results=k, where=where,
                    include=["documents", "metadatas", "distances"])
    hits = []
    for cid, doc, meta, dist in zip(res["ids"][0], res["documents"][0],
                                    res["metadatas"][0], res["distances"][0]):
        hits.append({**meta, "chunk_id": cid, "text": doc, "score": round(1 - dist, 4)})
    return hits