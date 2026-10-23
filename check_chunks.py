
from paperpilot.ingest import (
    parse_pdf,
    chunk_paragraphs,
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

print("\n===== PAPER INFORMATION =====")
print("Title:", title)
print("Paragraphs:", len(paragraphs))
print("Chunks:", len(chunks))

print("\n===== FIRST 5 CHUNKS =====")

for chunk in chunks[:5]:

    print("\nChunk ID:", chunk.chunk_id)
    print("Section:", chunk.section)
    print("Page:", chunk.page)
    print("Word count:", len(chunk.text.split()))
    print("Text:", chunk.text[:350])
    print("-" * 60)

print("\n===== VALIDATION =====")

assert len(chunks) > 0, "No chunks were created!"

assert all(
    len(chunk.text.split()) <= settings.chunk_words
    for chunk in chunks
), "A chunk exceeded the word limit!"

assert len({
    chunk.chunk_id for chunk in chunks
}) == len(chunks), "Duplicate chunk IDs detected!"

print("All basic chunking checks passed!")
