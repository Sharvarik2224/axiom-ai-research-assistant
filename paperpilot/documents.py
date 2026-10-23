
from pathlib import Path

from .config import settings
from .ingest import parse_pdf, chunk_paragraphs
from .store import get_collection, index_chunks


def add_paper(file_bytes: bytes, filename: str):
    """Save, parse, and index a research PDF."""

    if not file_bytes.startswith(b"%PDF-"):
        raise ValueError("Please upload a valid PDF file.")

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    # Parse the uploaded PDF from a temporary file.
    import tempfile

    with tempfile.NamedTemporaryFile(
        suffix=".pdf", delete=False
    ) as temp_file:
        temp_file.write(file_bytes)
        temp_path = Path(temp_file.name)

    try:
        paper_id, title, paragraphs = parse_pdf(str(temp_path))

        chunks = chunk_paragraphs(
            paper_id=paper_id,
            title=title,
            paragraphs=paragraphs,
        )

        if not chunks:
            raise ValueError("No readable text found in this PDF.")

        # Save using the ID produced by the PDF parser.
        saved_path = upload_dir / f"{paper_id}.pdf"

        # Index first, then persist the PDF.
        count = index_chunks(chunks)
        saved_path.write_bytes(file_bytes)

        return {
            "paper_id": paper_id,
            "title": title,
            "filename": filename,
            "chunks": count,
        }

    finally:
        temp_path.unlink(missing_ok=True)


def list_papers():
    """List unique papers currently indexed in ChromaDB."""

    collection = get_collection()

    if collection.count() == 0:
        return []

    records = collection.get(include=["metadatas"])
    papers = {}

    for metadata in records["metadatas"]:
        if not metadata:
            continue

        paper_id = metadata["paper_id"]

        if paper_id not in papers:
            papers[paper_id] = {
                "paper_id": paper_id,
                "title": metadata["title"],
                "chunks": 0,
            }

        papers[paper_id]["chunks"] += 1

    return sorted(
        papers.values(),
        key=lambda paper: paper["title"].lower(),
    )


def delete_paper(paper_id: str):
    """Delete indexed chunks and their associated saved PDF."""

    collection = get_collection()

    collection.delete(
        where={"paper_id": paper_id}
    )

    pdf_path = Path(settings.upload_dir) / f"{paper_id}.pdf"
    pdf_path.unlink(missing_ok=True)

    return True
