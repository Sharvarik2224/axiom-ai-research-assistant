
from paperpilot.ingest import parse_pdf, chunk_paragraphs
from paperpilot.store import (
    get_collection,
    index_chunks,
    search_chunks,
)
from paperpilot.config import settings


pdf_path = "data/papers/attention.pdf"

paper_id, title, paragraphs = parse_pdf(pdf_path)

chunks = chunk_paragraphs(
    paper_id=paper_id,
    title=title,
    paragraphs=paragraphs,
    chunk_words=settings.chunk_words,
    overlap=settings.chunk_overlap,
)

print("\n===== INDEXING PAPER =====")
print("Title:", title)
print("Chunks:", len(chunks))

stored = index_chunks(chunks)

print("Indexed chunks:", stored)
print("Database count:", get_collection().count())

print("\n===== SEARCH TEST =====")

question = "What is the Transformer architecture?"

results = search_chunks(
    question,
    top_k=3,
    paper_id=paper_id,
)

for i, result in enumerate(results, start=1):
    print(f"\nRESULT {i}")
    print("Section:", result["metadata"]["section"])
    print("Page:", result["metadata"]["page"])
    print("Distance:", round(result["distance"], 4))
    print("Text:", result["text"][:400])
    print("-" * 60)
