
import os

from google import genai
from google.genai import types

from .config import settings
from .service import retrieve_evidence, format_evidence


SYSTEM_PROMPT = """
You are PaperPilot, an AI research-paper assistant.

Rules:
1. Answer using only the provided research-paper evidence.
2. Do not invent facts, quotations, or citations.
3. Cite supporting passages using [Source N, page P].
4. If the evidence is insufficient, say so clearly.
5. Explain technical concepts accurately and concisely.
"""


def answer_question(
    question: str,
    paper_id: str | None = None,
    top_k: int | None = None,
):
    """Retrieve research evidence and generate a grounded answer."""

    if not question.strip():
        raise ValueError("Question cannot be empty.")

    evidence = retrieve_evidence(
        question=question,
        paper_id=paper_id,
        top_k=top_k,
    )

    if not evidence:
        return {
            "answer": "No relevant evidence was found.",
            "sources": [],
        }

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY is missing from your .env file."
        )

    client = genai.Client(api_key=api_key)

    prompt = f"""
Research question:
{question}

Retrieved research-paper evidence:
{format_evidence(evidence)}

Write an answer supported by the evidence above.

Use citations in the format [Source N, page P],
matching the source numbers and pages provided.

Do not include claims that the evidence does not support.
"""

    response = client.models.generate_content(
        model=settings.llm_model or "gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.1,
        ),
    )

    return {
        "answer": response.text or "No answer was generated.",
        "sources": evidence,
    }
