
"""
AXIOM — CITATION SUPPORT EVALUATION

1. Ask real research questions through FastAPI.
2. Extract citations from generated answers.
3. Match citations to retrieved evidence.
4. Save a CSV for manual citation verification.
5. Calculate a score after review.

Commands:
    python evaluate_citations.py generate
    python evaluate_citations.py score

Requires:
    pip install requests

Notes:
- Generation uses your existing Gemini free-tier quota.
- Scoring makes no API calls.
- Does not modify PDFs or ChromaDB.
"""

import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import requests


API_URL = "http://127.0.0.1:8000"
OUTPUT_DIR = Path("evaluation_results")
OUTPUT_DIR.mkdir(exist_ok=True)

TRANSFORMER = "a639448e61be"
RAG = "62d3275b909c"

TEST_CASES = [
    {
        "id": "T01",
        "paper_id": TRANSFORMER,
        "question": "What is self-attention in the Transformer?"
    },
    {
        "id": "T02",
        "paper_id": TRANSFORMER,
        "question": "Why does the Transformer use positional encoding?"
    },
    {
        "id": "T03",
        "paper_id": TRANSFORMER,
        "question": "How does multi-head attention work?"
    },
    {
        "id": "T04",
        "paper_id": RAG,
        "question": "How does RAG combine parametric and non-parametric memory?"
    },
    {
        "id": "T05",
        "paper_id": RAG,
        "question": "What is the role of the Dense Passage Retriever?"
    },
    {
        "id": "T06",
        "paper_id": RAG,
        "question": "How can RAG update its knowledge without retraining?"
    },
]

# Matches individual references such as:
# Source 2, page 6
# Source 1, Page 3; Source 4, page 5
CITATION_PATTERN = re.compile(
    r"\bSource\s+(\d+)\s*,\s*(?:page|p\.)\s*(\d+)",
    flags=re.IGNORECASE,
)

REVIEW_FIELDS = [
    "test_id",
    "question",
    "cited_claim",
    "citation",
    "source_number",
    "cited_page",
    "actual_source_page",
    "paper_title",
    "source_excerpt",
    "reference_matches_source_0_or_1",
    "claim_supported_0_or_1",
    "notes",
]


def extract_cited_claim(answer, match_start):
    """
    Approximate the sentence containing the citation.
    Reviewers should check the full answer when needed.
    """
    prefix = answer[:match_start]

    boundaries = [
        prefix.rfind("\n"),
        prefix.rfind(". "),
        prefix.rfind("? "),
        prefix.rfind("! "),
    ]

    start = max(boundaries)

    if start >= 0:
        start += 1

    claim = answer[start:match_start].strip()
    return claim[-650:]


def generate():
    print("=" * 65)
    print("AXIOM — CITATION EVALUATION")
    print("=" * 65)

    try:
        response = requests.get(
            f"{API_URL}/health",
            timeout=30,
        )
        response.raise_for_status()
    except requests.RequestException as error:
        print("Backend unavailable:", error)
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    review_path = (
        OUTPUT_DIR / f"citation_review_{timestamp}.csv"
    )
    answers_path = (
        OUTPUT_DIR / f"citation_answers_{timestamp}.json"
    )

    rows = []
    answers = []
    errors = []

    for case in TEST_CASES:
        print(f"\n[{case['id']}] {case['question']}")

        try:
            response = requests.post(
                f"{API_URL}/ask",
                json={
                    "question": case["question"],
                    "paper_id": case["paper_id"],
                    "top_k": 10,
                },
                timeout=180,
            )
            if not response.ok:
                print("HTTP STATUS:", response.status_code)
                print("BACKEND ERROR:", response.text[:3000])
                response.raise_for_status()

            data = response.json()
            answer = str(data.get("answer") or "")
            sources = data.get("sources") or []

            if not isinstance(sources, list):
                sources = []

            answers.append({
                "test_id": case["id"],
                "question": case["question"],
                "answer": answer,
                "sources": sources,
            })

            matches = list(
                CITATION_PATTERN.finditer(answer)
            )

            print("Citations detected:", len(matches))

            for match in matches:
                source_number = int(match.group(1))
                cited_page = int(match.group(2))

                source_index = source_number - 1

                source = (
                    sources[source_index]
                    if 0 <= source_index < len(sources)
                    and isinstance(sources[source_index], dict)
                    else {}
                )

                actual_page = source.get("page")

                try:
                    actual_page_int = int(actual_page)
                except (ValueError, TypeError):
                    actual_page_int = None

                reference_matches = int(
                    bool(source)
                    and cited_page == actual_page_int
                )

                rows.append({
                    "test_id": case["id"],
                    "question": case["question"],
                    "cited_claim": extract_cited_claim(
                        answer,
                        match.start(),
                    ),
                    "citation": match.group(0),
                    "source_number": source_number,
                    "cited_page": cited_page,
                    "actual_source_page": actual_page,
                    "paper_title": source.get("title", ""),
                    "source_excerpt": source.get("text", ""),
                    "reference_matches_source_0_or_1":
                        reference_matches,
                    "claim_supported_0_or_1": "",
                    "notes": "",
                })

        except (requests.RequestException, ValueError) as error:
            print("FAILED:", error)
            errors.append({
                "test_id": case["id"],
                "error": str(error),
            })

    with open(
        review_path,
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=REVIEW_FIELDS,
        )
        writer.writeheader()
        writer.writerows(rows)

    with open(
        answers_path,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            {
                "answers": answers,
                "errors": errors,
                "citation_count": len(rows),
            },
            file,
            indent=2,
            ensure_ascii=False,
        )

    print("\n" + "=" * 65)
    print("GENERATION COMPLETE")
    print("=" * 65)
    print(f"Successful answers: {len(answers)}/{len(TEST_CASES)}")
    print(f"Citation occurrences: {len(rows)}")
    print("Review CSV:", review_path)
    print("Full answers:", answers_path)
    print("\nNEXT: Review claim_supported_0_or_1")
    print("using the actual source excerpts.")
    print("Then run: python evaluate_citations.py score")


def score():
    files = sorted(
        OUTPUT_DIR.glob("citation_review_*.csv"),
        key=lambda path: path.stat().st_mtime,
    )

    if not files:
        print("No citation review CSV found.")
        print("Run generate first.")
        return

    path = files[-1]

    with open(
        path,
        newline="",
        encoding="utf-8-sig",
    ) as file:
        rows = list(csv.DictReader(file))

    if not rows:
        print("No citations were detected.")
        return

    reviewed = [
        row for row in rows
        if row["claim_supported_0_or_1"].strip() in ("0", "1")
    ]

    print("=" * 65)
    print("AXIOM — CITATION SUPPORT RESULTS")
    print("=" * 65)
    print("Review file:", path)
    print("Total citation occurrences:", len(rows))
    print("Manually reviewed:", len(reviewed))

    if len(reviewed) != len(rows):
        print(
            "\nREVIEW INCOMPLETE: Fill every "
            "claim_supported_0_or_1 cell with 0 or 1."
        )
        return

    supported = sum(
        int(row["claim_supported_0_or_1"])
        for row in reviewed
    )

    reference_matches = sum(
        int(row["reference_matches_source_0_or_1"])
        for row in reviewed
    )

    total = len(reviewed)

    citation_precision = supported / total * 100
    reference_accuracy = reference_matches / total * 100

    print(
        f"\nCitation support precision: "
        f"{citation_precision:.2f}% "
        f"({supported}/{total})"
    )

    print(
        f"Reference/page consistency: "
        f"{reference_accuracy:.2f}% "
        f"({reference_matches}/{total})"
    )

    print(
        "\nNote: This measures manually reviewed "
        "citation occurrences, not all factual claims."
    )


if __name__ == "__main__":
    command = (
        sys.argv[1].lower()
        if len(sys.argv) > 1
        else ""
    )

    if command == "generate":
        generate()
    elif command == "score":
        score()
    else:
        print("Usage:")
        print("  python evaluate_citations.py generate")
        print("  python evaluate_citations.py score")
