
from functools import lru_cache
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

from .config import settings


@lru_cache(maxsize=1)
def get_embedding_model():
    """Load the embedding model only once."""
    return SentenceTransformer(settings.embed_model)


def get_collection():
    """Open or create our persistent ChromaDB collection."""

    Path(settings.chroma_dir).mkdir(
        parents=True,
        exist_ok=True,
    )

    client = chromadb.PersistentClient(
        path=settings.chroma_dir
    )

    return client.get_or_create_collection(
        name="paperpilot_chunks",
        metadata={"hnsw:space": "cosine"},
    )


def index_chunks(chunks):
    """Convert chunks into vectors and store them."""

    if not chunks:
        return 0

    model = get_embedding_model()
    collection = get_collection()

    texts = [chunk.text for chunk in chunks]

    embeddings = model.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=True,
    ).tolist()

    collection.upsert(
        ids=[chunk.chunk_id for chunk in chunks],
        documents=texts,
        embeddings=embeddings,
        metadatas=[
            {
                "paper_id": chunk.paper_id,
                "title": chunk.title,
                "section": chunk.section,
                "page": chunk.page,
            }
            for chunk in chunks
        ],
    )

    return len(chunks)


def search_chunks(question, top_k=None, paper_id=None):
    """Search for chunks relevant to a question."""

    model = get_embedding_model()
    collection = get_collection()

    if collection.count() == 0:
        return []

    k = top_k or settings.top_k

    query_vector = model.encode(
        [question],
        normalize_embeddings=True,
    ).tolist()

    search_filter = (
        {"paper_id": paper_id}
        if paper_id
        else None
    )

    results = collection.query(
        query_embeddings=query_vector,
        n_results=min(k, collection.count()),
        where=search_filter,
        include=[
            "documents",
            "metadatas",
            "distances",
        ],
    )

    matches = []

    for index, chunk_id in enumerate(results["ids"][0]):
        matches.append({
            "chunk_id": chunk_id,
            "text": results["documents"][0][index],
            "metadata": results["metadatas"][0][index],
            "distance": results["distances"][0][index],
        })

    return matches
