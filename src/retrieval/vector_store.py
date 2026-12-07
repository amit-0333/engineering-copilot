import re
import chromadb
from src.config import CHROMA_DIR, EMBEDDING_MODEL, CHUNK_SIZE_TOKENS


def collection_name():
    # One collection per setting, so later experiments do not overwrite each other
    slug = re.sub(r"[^a-zA-Z0-9]", "", EMBEDDING_MODEL.split("/")[-1])
    return f"fastapi_c{CHUNK_SIZE_TOKENS}_{slug}"


def get_collection():
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return client.get_or_create_collection(name=collection_name(),
                                           metadata={"hnsw:space": "cosine"})


def search(query_embedding, k):
    res = get_collection().query(query_embeddings=[query_embedding], n_results=k,
                                 include=["documents", "metadatas", "distances"])
    hits = []
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        hits.append({**meta, "text": doc, "score": round(1 - dist, 4)})
    return hits