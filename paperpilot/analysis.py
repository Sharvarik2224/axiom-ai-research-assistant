
import os

from google import genai
from google.genai import types

from .config import settings
from .documents import list_papers
from .store import get_collection


def get_gemini_client():
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY is missing from your .env file."
        )

    return genai.Client(api_key=api_key)


def get_paper(paper_id):
    for paper in list_papers():
        if paper["paper_id"] == paper_id:
            return paper

    raise ValueError("Research paper not found.")


def get_paper_context(paper_id, max_chars=45000):
    collection = get_collection()

    records = collection.get(
        where={"paper_id": paper_id},
        include=["documents", "metadatas"],
    )

    chunks = []

    for text, metadata in zip(
        records["documents"],
        records["metadatas"],
    ):
        chunks.append({
            "text": text,
            "page": metadata["page"],
            "section": metadata["section"],
        })

    if not chunks:
        raise ValueError("No indexed content found.")

    chunks.sort(
        key=lambda item: (
            item["page"],
            item["section"],
        )
    )

    context_blocks = []
    total_chars = 0

    for chunk in chunks:
        block = (
            f"[Page {chunk['page']} | "
            f"Section: {chunk['section']}]\n"
            f"{chunk['text']}"
        )

        if total_chars + len(block) > max_chars:
            break

        context_blocks.append(block)
        total_chars += len(block)

    if not context_blocks:
        raise ValueError(
            "Paper content exceeds the context limit."
        )

    return "\n\n".join(context_blocks)


def generate_text(prompt):
    client = get_gemini_client()

    response = client.models.generate_content(
        model=settings.llm_model or "gemini-3.1-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.1,
            system_instruction=(
                "You are PaperPilot, a research analysis assistant. "
                "Use only the provided research-paper content. "
                "Never invent facts, findings, or citations. "
                "If information is missing, say so clearly. "
                "Cite supporting claims using the supplied page numbers."
            ),
        ),
    )

    if not response.text:
        raise RuntimeError("Gemini returned an empty response.")

    return response.text


def summarize_paper(paper_id):
    paper = get_paper(paper_id)
    context = get_paper_context(paper_id)

    prompt = f"""
Analyze the following research paper.

PAPER TITLE:
{paper['title']}

PAPER CONTENT:
{context}

Generate a structured academic summary using these headings:

## Research Objective
## Problem Addressed
## Methodology
## Key Contributions
## Experimental Results
## Limitations
## Conclusion

Requirements:
- Explain each section clearly.
- Use only the provided paper content.
- Cite relevant page numbers using [Page N].
- Do not invent quantitative results.
- If a section lacks supporting information, say so.
"""

    summary = generate_text(prompt)

    return {
        "paper_id": paper_id,
        "title": paper["title"],
        "summary": summary,
    }


def compare_papers(paper_id_1, paper_id_2):
    if paper_id_1 == paper_id_2:
        raise ValueError(
            "Please select two different research papers."
        )

    paper_1 = get_paper(paper_id_1)
    paper_2 = get_paper(paper_id_2)

    context_1 = get_paper_context(
        paper_id_1,
        max_chars=22000,
    )

    context_2 = get_paper_context(
        paper_id_2,
        max_chars=22000,
    )

    prompt = f"""
Compare the following two research papers.

PAPER A:
Title: {paper_1['title']}

Content:
{context_1}

PAPER B:
Title: {paper_2['title']}

Content:
{context_2}

Produce an academic comparison with these sections:

## Overview
Briefly introduce both papers.

## Side-by-Side Comparison
Create a Markdown table comparing:
- Research problem
- Proposed approach
- Model architecture
- Training methodology
- Evaluation methods
- Main contributions
- Limitations

## Key Similarities
Explain their meaningful similarities.

## Key Differences
Explain their meaningful differences.

## Strengths and Limitations
Discuss each paper separately.

## Conclusion
Explain how the two research approaches differ
and what each contributes.

Rules:
- Use only the provided paper content.
- Clearly distinguish Paper A and Paper B.
- Cite claims as [Paper A, Page N] or [Paper B, Page N].
- Do not invent performance metrics or experimental findings.
- If evidence is missing, state that explicitly.
"""

    comparison = generate_text(prompt)

    return {
        "paper_a": paper_1["title"],
        "paper_b": paper_2["title"],
        "comparison": comparison,
    }
