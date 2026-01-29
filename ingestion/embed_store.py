from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from pathlib import Path

chunks = (
    Path("../data/manuals/chunks.txt")
    .read_text(encoding="utf-8", errors="ignore")
    .split("\n\n")
)

model = SentenceTransformer("BAAI/bge-small-en")

client = QdrantClient(path="../indexes/qdrant")

vectors = model.encode(chunks, show_progress_bar=True)

client.recreate_collection(
    collection_name="manual",
    vectors_config={"size":384,"distance":"Cosine"}
)

client.upload_collection(
    collection_name="manual",
    vectors=vectors.tolist(),
    payload=[{"text":c} for c in chunks]
)

print("Vector DB ready.")