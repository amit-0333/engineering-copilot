import argparse
from src.config import CHUNK_SIZE_TOKENS, EMBEDDING_MODEL
from src.ingest.chunk import build_chunks
from src.retrieval.embeddings import embed_documents
from src.retrieval.vector_store import get_collection, collection_name

META_KEYS = ["source_type", "url", "title", "section", "date", "discussion_number", "answered"]
BATCH = 256


def build(chunk_tokens, model, chunking):
    col = get_collection(chunk_tokens, model, chunking)
    name = collection_name(chunk_tokens, model, chunking)
    if col.count() > 0:
        print(f"{name} already has {col.count()} chunks, skipping.")
        return
    chunks = build_chunks(chunk_tokens, chunking)
    print(f"Embedding {len(chunks)} chunks for {name}")
    for start in range(0, len(chunks), BATCH):
        batch = chunks[start:start + BATCH]
        texts = [c["text"] for c in batch]
        # Chroma does not accept None values in metadata, so we drop them
        metas = [{k: c[k] for k in META_KEYS if c[k] is not None} for c in batch]
        col.add(ids=[c["chunk_id"] for c in batch], documents=texts,
                embeddings=embed_documents(texts, model), metadatas=metas)
    print(f"Done. {name} has {col.count()} chunks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--chunk-tokens", type=int, default=CHUNK_SIZE_TOKENS)
    parser.add_argument("--model", default=EMBEDDING_MODEL)
    parser.add_argument("--chunking", choices=["heading", "fixed"], default="heading")
    args = parser.parse_args()
    build(args.chunk_tokens, args.model, args.chunking)