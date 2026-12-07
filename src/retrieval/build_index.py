from src.ingest.chunk import build_chunks
from src.retrieval.embeddings import embed_documents
from src.retrieval.vector_store import get_collection, collection_name

META_KEYS = ["source_type", "url", "title", "section", "date", "discussion_number", "answered"]
BATCH = 256


def main():
    col = get_collection()
    if col.count() > 0:
        print(f"Collection {collection_name()} already has {col.count()} chunks. "
              f"Delete the chroma_db folder to rebuild.")
        return
    chunks = build_chunks()
    print(f"Embedding {len(chunks)} chunks")
    for start in range(0, len(chunks), BATCH):
        batch = chunks[start:start + BATCH]
        texts = [c["text"] for c in batch]
        # Chroma does not accept None values in metadata, so we drop them
        metas = [{k: c[k] for k in META_KEYS if c[k] is not None} for c in batch]
        col.add(ids=[c["chunk_id"] for c in batch], documents=texts,
                embeddings=embed_documents(texts), metadatas=metas)
    print(f"Done. Collection {collection_name()} has {col.count()} chunks.")


if __name__ == "__main__":
    main()