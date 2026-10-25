
from pathlib import Path
import hashlib

from .config import settings
from .ingest import parse_pdf, chunk_paragraphs
from .store import get_collection, index_chunks


def add_paper(file_bytes: bytes, filename: str):
    """Save, parse, and index a PDF."""

    if not file_bytes.startswith(b"%PDF-"):
        raise ValueError("Please upload a valid PDF file.")

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    paper_id = hashlib.sha1(file_bytes).hexdigest()[:12]
    pdf_path = upload_dir / f"{paper_id}.pdf"

    pdf_path.write_bytes(file_bytes)

    try:
        parsed_id, title, paragraphs = parse_pdf(str(pdf_path))

        chunks = chunk_paragraphs(
            paper_id=parsed_id,
            title=title,
            paragraphs=paragraphs,
        )

        if not chunks:
            raise ValueError("No readable text found in this PDF.")

        indexed_count = index_chunks(chunks)

        return {
            "paper_id": parsed_id,
            "title": title,
            "filename": filename,
            "chunks": indexed_count,
        }

    except Exception:
        # Preserve existing uploads, but remove a newly
        # saved file when ingestion fails.
        if pdf_path.exists():
            pdf_path.unlink()
        raise


def list_papers():
    """Return unique indexed papers."""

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
        key=lambda item: item["title"].lower(),
    )


def delete_paper(paper_id: str):
    """Delete a paper's indexed chunks and saved PDF."""

    collection = get_collection()

    collection.delete(
        where={"paper_id": paper_id}
    )

    pdf_path = Path(settings.upload_dir) / f"{paper_id}.pdf"

    if pdf_path.exists():
        pdf_path.unlink()

    return True
