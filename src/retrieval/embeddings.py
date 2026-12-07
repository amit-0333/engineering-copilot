from sentence_transformers import SentenceTransformer
from src.config import EMBEDDING_MODEL

_model = None
# bge models work better when the query (not the documents) gets this prefix
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer(EMBEDDING_MODEL)
    return _model


def embed_documents(texts):
    return get_model().encode(texts, batch_size=32, normalize_embeddings=True,
                              show_progress_bar=True).tolist()


def embed_query(question):
    prefix = QUERY_PREFIX if "bge" in EMBEDDING_MODEL.lower() else ""
    return get_model().encode(prefix + question, normalize_embeddings=True).tolist()