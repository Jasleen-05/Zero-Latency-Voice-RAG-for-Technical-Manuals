import asyncio
from pathlib import Path
from typing import List

from sentence_transformers import SentenceTransformer, CrossEncoder
from qdrant_client import QdrantClient
from rank_bm25 import BM25Okapi

# -----------------------------
# LOAD MODELS + INDEXES
# -----------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

CHUNKS_PATH = BASE_DIR / "data" / "manuals" / "chunks.txt"
QDRANT_PATH = BASE_DIR / "indexes" / "qdrant"

chunks = CHUNKS_PATH.read_text(encoding="utf-8", errors="ignore").split("\n\n")

embedding_model = SentenceTransformer("BAAI/bge-small-en")
reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")

client = QdrantClient(path=str(QDRANT_PATH))

bm25 = BM25Okapi([c.split() for c in chunks])


# -----------------------------
# UTILS
# -----------------------------

def embed(text: str):
    return embedding_model.encode(text).tolist()


# -----------------------------
# QUERY REWRITE
# -----------------------------

async def rewrite_query(llm, history: List[str], query: str) -> str:

    prompt = f"""
Conversation so far:
{history}

User question: {query}

Rewrite into a standalone technical question.
Only output the rewritten query.
"""

    rewritten = await llm(prompt)
    return rewritten.strip()


# -----------------------------
# HYBRID SEARCH
# -----------------------------

async def hybrid_search(query: str, k: int = 20):

    dense_hits = client.query_points(
        collection_name="manual",
        prefetch=[],
        query=embed(query),
        limit=k,
    )

    sparse_ids = bm25.get_top_n(query.split(), chunks, n=k)

    dense_texts = [hit.payload["text"] for hit in dense_hits.points]

    merged = list(set(dense_texts + sparse_ids))

    return merged

# -----------------------------
# RERANK
# -----------------------------

async def rerank(query: str, docs: List[str], top_k: int = 5):

    pairs = [(query, d) for d in docs]

    scores = reranker.predict(pairs)

    ranked = sorted(
        zip(docs, scores),
        key=lambda x: x[1],
        reverse=True,
    )

    return [d for d, _ in ranked[:top_k]]


# -----------------------------
# FULL RAG PIPE
# -----------------------------

async def run_rag(query: str):

    docs = await hybrid_search(query)

    top_docs = await rerank(query, docs)

    return top_docs