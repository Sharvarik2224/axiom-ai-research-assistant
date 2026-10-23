
from functools import lru_cache
import re

from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder

from .config import settings
from .store import get_collection, search_chunks


RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


@lru_cache(maxsize=1)
def get_reranker():
    return CrossEncoder(RERANK_MODEL)


def tokenize(text):
    return re.findall(r"\b\w+\b", text.lower())


def reciprocal_rank_fusion(ranked_lists, k=60):
    """Combine ranked results using reciprocal rank fusion."""
    combined = {}

    for ranked_list in ranked_lists:
        for rank, result in enumerate(ranked_list, start=1):
            chunk_id = result["chunk_id"]

            if chunk_id not in combined:
                combined[chunk_id] = {
                    **result,
                    "fusion_score": 0.0,
                }

            combined[chunk_id]["fusion_score"] += 1 / (k + rank)

    return sorted(
        combined.values(),
        key=lambda item: item["fusion_score"],
        reverse=True,
    )


def hybrid_search(question, paper_id=None, top_k=None):
    """Retrieve with semantic search + BM25, then rerank."""

    if not question.strip():
        raise ValueError("Question cannot be empty.")

    top_k = top_k or settings.top_k
    candidate_count = max(20, top_k * 4)

    collection = get_collection()

    if collection.count() == 0:
        return []

    # Step 1: Dense semantic retrieval.
    dense_results = search_chunks(
        question=question,
        top_k=candidate_count,
        paper_id=paper_id,
    )

    # Step 2: Retrieve documents for BM25.
    where = {"paper_id": paper_id} if paper_id else None

    records = collection.get(
        where=where,
        include=["documents", "metadatas"],
    )

    documents = records["documents"]
    ids = records["ids"]
    metadatas = records["metadatas"]

    if not documents:
        return []

    tokenized_corpus = [tokenize(doc) for doc in documents]

    bm25 = BM25Okapi(tokenized_corpus)
    bm25_scores = bm25.get_scores(tokenize(question))

    ranked_indices = sorted(
        range(len(documents)),
        key=lambda i: bm25_scores[i],
        reverse=True,
    )[:candidate_count]

    bm25_results = []

    for i in ranked_indices:
        bm25_results.append(
            {
                "chunk_id": ids[i],
                "text": documents[i],
                "metadata": metadatas[i],
                "distance": None,
                "bm25_score": float(bm25_scores[i]),
            }
        )

    # Step 3: Fuse semantic and keyword rankings.
    fused_results = reciprocal_rank_fusion(
        [dense_results, bm25_results]
    )

    # Step 4: Cross-encoder reranking.
    pairs = [
        (question, result["text"])
        for result in fused_results
    ]

    rerank_scores = get_reranker().predict(pairs)

    for result, score in zip(fused_results, rerank_scores):
        result["rerank_score"] = float(score)

    fused_results.sort(
        key=lambda item: item["rerank_score"],
        reverse=True,
    )

    return fused_results[:top_k]
