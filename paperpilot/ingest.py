
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf as fitz

from .config import settings


HEADING = re.compile(
    r"^\s*(\d+(\.\d+)*\.?\s+)?"
    r"(abstract|introduction|related work|background|"
    r"methods?|methodology|approach|experiments?|"
    r"results|discussion|limitations|conclusions?|"
    r"references)\s*$",
    re.I
)


@dataclass
class Chunk:
    chunk_id: str
    paper_id: str
    title: str
    section: str
    page: int
    text: str


def file_id(path: str) -> str:
    return hashlib.sha1(
        Path(path).read_bytes()
    ).hexdigest()[:12]


def clean(text: str) -> str:
    text = text.replace("-\n", "")
    text = re.sub(r"\s*\n\s*", " ", text)
    return re.sub(r"\s{2,}", " ", text).strip()




def guess_title(doc, path: str) -> str:
    """Find a likely research-paper title on the first page."""

    page = doc[0]
    candidates = []

    for block in page.get_text("dict")["blocks"]:
        if "lines" not in block:
            continue

        for line in block["lines"]:
            spans = line["spans"]

            text = " ".join(
                span["text"].strip()
                for span in spans
            ).strip()

            if not text:
                continue

            lower = text.lower()

            # Ignore common non-title content.
            if any(term in lower for term in [
                "arxiv:",
                "permission",
                "attribution",
                "copyright",
                "http://",
                "https://",
            ]):
                continue

            if "@" in text:
                continue

            if not 12 <= len(text) <= 180:
                continue

            # Ignore lines that are mostly numbers or symbols.
            letters = sum(c.isalpha() for c in text)

            if letters / len(text) < 0.65:
                continue

            font_size = max(span["size"] for span in spans)

            # Prefer large text near the upper part of the page.
            vertical_position = line["bbox"][1]

            candidates.append(
                (font_size, vertical_position, text)
            )

    if candidates:
        candidates.sort(
            key=lambda item: (-item[0], item[1])
        )

        return candidates[0][2]

    return Path(path).stem




def parse_pdf(path: str):
    """Extract paper ID, title, and page-tagged paragraphs."""

    doc = fitz.open(path)

    try:
        pid = file_id(path)
        title = guess_title(doc, path)

        paragraphs = []
        section = "Front Matter"
        done = False

        for pno, page in enumerate(doc, start=1):

            for blk in page.get_text("blocks", sort=True):

                txt = blk[4]
                kind = blk[6]

                if kind != 0:
                    continue

                txt = clean(txt)

                match = HEADING.match(txt)

                if match:
                    section = match.group(3).title()

                    if section == "References":
                        done = True
                        break

                    continue

                if len(txt) >= 25:
                    paragraphs.append(
                        (txt, section, pno)
                    )

            if done:
                break

        return pid, title, paragraphs

    finally:
        doc.close()


def chunk_paragraphs(
    paper_id: str,
    title: str,
    paragraphs: list[tuple[str, str, int]],
    chunk_words: int = 220,
    overlap: int = 40,
) -> list[Chunk]:
    """Create chunks without crossing page or section boundaries."""

    if chunk_words <= 0:
        raise ValueError("chunk_words must be positive")

    if not 0 <= overlap < chunk_words:
        raise ValueError("Invalid overlap value")

    chunks = []
    current_words = []
    current_section = None
    current_page = None

    def save_chunk():
        if not current_words:
            return

        chunks.append(
            Chunk(
                chunk_id=f"{paper_id}-{len(chunks):04d}",
                paper_id=paper_id,
                title=title,
                section=current_section,
                page=current_page,
                text=" ".join(current_words),
            )
        )

    for paragraph, section, page in paragraphs:

        # Skip front matter for research-focused retrieval.
        if section == "Front Matter":
            continue

        # Start fresh whenever page or section changes.
        if (
            section != current_section
            or page != current_page
        ):
            save_chunk()

            current_words = []
            current_section = section
            current_page = page

        words = paragraph.split()
        position = 0

        while position < len(words):
            space = chunk_words - len(current_words)
            take = min(space, len(words) - position)

            current_words.extend(
                words[position:position + take]
            )
            position += take

            if len(current_words) == chunk_words:
                save_chunk()

                # Keep overlap only when more text remains.
                current_words = (
                    current_words[-overlap:]
                    if overlap and position < len(words)
                    else []
                )

    save_chunk()
    return chunks
