
from .config import settings
from .retrieval import hybrid_search


def retrieve_evidence(
    question: str,
    paper_id: str | None = None,
    top_k: int | None = None,
):
    if not question.strip():
        raise ValueError("Question cannot be empty.")

    results = hybrid_search(
        question=question,
        paper_id=paper_id,
        top_k=top_k or settings.top_k,
    )

    evidence = []

    for result in results:
        metadata = result["metadata"]

        evidence.append(
            {
                "chunk_id": result["chunk_id"],
                "text": result["text"],
                "paper_id": metadata["paper_id"],
                "title": metadata["title"],
                "section": metadata["section"],
                "page": metadata["page"],
                "distance": result.get("distance"),
                "rerank_score": result.get("rerank_score"),
            }
        )

    return evidence


def format_evidence(evidence):
    if not evidence:
        return "No relevant passages were retrieved."

    blocks = []

    for i, item in enumerate(evidence, start=1):
        blocks.append(
            f"[Source {i}]\n"
            f"Paper: {item['title']}\n"
            f"Section: {item['section']}\n"
            f"Page: {item['page']}\n"
            f"Chunk ID: {item['chunk_id']}\n"
            f"Text: {item['text']}"
        )

    return "\n\n".join(blocks)
