from sentence_transformers import SentenceTransformer
from src.config import EMBEDDING_MODEL

_models = {}
# bge models work better when the query (not the documents) gets this prefix
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def get_model(name=EMBEDDING_MODEL):
    if name not in _models:
        _models[name] = SentenceTransformer(name)
    return _models[name]


def embed_documents(texts, model_name=EMBEDDING_MODEL):
    return get_model(model_name).encode(texts, batch_size=32, normalize_embeddings=True,
                                        show_progress_bar=True).tolist()


def embed_query(question, model_name=EMBEDDING_MODEL):
    prefix = QUERY_PREFIX if "bge" in model_name.lower() else ""
    return get_model(model_name).encode(prefix + question, normalize_embeddings=True).tolist()