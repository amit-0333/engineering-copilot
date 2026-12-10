import shutil
import chromadb
from src.config import ROOT, CHROMA_DIR
from src.retrieval.vector_store import collection_name

OUT = ROOT / "deploy" / "chroma_db"
BATCH = 500


def main():
    name = collection_name()
    source = chromadb.PersistentClient(path=str(CHROMA_DIR)).get_collection(name)
    data = source.get(include=["documents", "metadatas", "embeddings"])
    total = len(data["ids"])
    if OUT.exists():
        shutil.rmtree(OUT)
    target = chromadb.PersistentClient(path=str(OUT)).get_or_create_collection(
        name=name, metadata={"hnsw:space": "cosine"})
    for i in range(0, total, BATCH):
        target.add(ids=data["ids"][i:i + BATCH],
                   documents=data["documents"][i:i + BATCH],
                   metadatas=data["metadatas"][i:i + BATCH],
                   embeddings=[list(map(float, e)) for e in data["embeddings"][i:i + BATCH]])
    print(f"Exported {target.count()} of {total} chunks from {name}")
    for f in sorted(OUT.rglob("*")):
        if f.is_file():
            print(f"  {f.relative_to(OUT)}  {f.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()