
"""
AXIOM - PHASE 9.2
Live RAG and Citation Evaluation

Tests:
1. Transformer self-attention
2. Transformer positional encoding
3. RAG parametric and non-parametric memory
4. RAG retrieval mechanism

Uses the real FastAPI /ask endpoint and Gemini.
Does not alter indexed papers.
"""

import csv
import json
from datetime import datetime
from pathlib import Path

import requests

API_URL = "http://127.0.0.1:8000"
OUTPUT_DIR = Path("evaluation_results")
OUTPUT_DIR.mkdir(exist_ok=True)

TEST_CASES = [
    {
        "id": "T01",
        "paper_id": "a639448e61be",
        "question": "What is self-attention in the Transformer architecture?",
        "expected_concepts": [
            "attention",
            "sequence",
        ],
    },
    {
        "id": "T02",
        "paper_id": "a639448e61be",
        "question": "Why does the Transformer use positional encoding?",
        "expected_concepts": [
            "position",
            "order",
        ],
    },
    {
        "id": "T03",
        "paper_id": "62d3275b909c",
        "question": "How does RAG combine parametric and non-parametric memory?",
        "expected_concepts": [
            "parametric",
            "non-parametric",
        ],
    },
    {
        "id": "T04",
        "paper_id": "62d3275b909c",
        "question": "What is the role of the retriever in RAG?",
        "expected_concepts": [
            "retriev",
            "document",
        ],
    },
]


def evaluate():
    print("\n" + "=" * 60)
    print("AXIOM - LIVE RAG EVALUATION")
    print("=" * 60)

    try:
        health = requests.get(
            f"{API_URL}/health",
            timeout=10,
        )
        health.raise_for_status()
        print("\nBackend connection: OK")
    except requests.RequestException as error:
        print(f"\nBackend unavailable: {error}")
        return

    results = []
    review_rows = []

    for test in TEST_CASES:
        print(f"\n{'-' * 60}")
        print(f"TEST: {test['id']}")
        print(f"QUESTION: {test['question']}")
        print("-" * 60)

        try:
            response = requests.post(
                f"{API_URL}/ask",
                json={
                    "question": test["question"],
                    "paper_id": test["paper_id"],
                    "top_k": 10,
                },
                timeout=180,
            )
            response.raise_for_status()
            data = response.json()

            answer = str(data.get("answer") or "")
            sources = data.get("sources") or []

            if not isinstance(sources, list):
                sources = []

            # Basic structural checks, not proof of factual accuracy.
            concepts_present = [
                concept
                for concept in test["expected_concepts"]
                if concept.lower() in answer.lower()
            ]

            matching_sources = [
                source
                for source in sources
                if isinstance(source, dict)
                and source.get("paper_id") == test["paper_id"]
            ]

            source_pages = [
                source.get("page")
                for source in matching_sources
                if source.get("page") is not None
            ]

            print("\nANSWER:")
            print(answer[:1800])

            print("\nAUTOMATIC CHECKS:")
            print(f"Answer returned: {bool(answer.strip())}")
            print(f"Sources returned: {len(sources)}")
            print(f"Sources from selected paper: {len(matching_sources)}")
            print(f"Sources with page numbers: {len(source_pages)}")
            print(
                "Expected keywords present:",
                f"{len(concepts_present)}/{len(test['expected_concepts'])}",
            )

            print("\nRETRIEVED EVIDENCE:")
            for index, source in enumerate(sources, start=1):
                if not isinstance(source, dict):
                    continue
                print(
                    f"\nSource {index}: "
                    f"{source.get('title', 'Unknown')} | "
                    f"Page {source.get('page', 'N/A')}"
                )
                print(str(source.get("text") or "")[:350])

            results.append({
                "test_id": test["id"],
                "question": test["question"],
                "paper_id": test["paper_id"],
                "answer": answer,
                "sources": sources,
                "expected_concepts": test["expected_concepts"],
                "concepts_present": concepts_present,
                "source_count": len(sources),
                "matching_source_count": len(matching_sources),
                "pages_present_count": len(source_pages),
                "error": None,
            })

            review_rows.append({
                "test_id": test["id"],
                "question": test["question"],
                "source_count": len(sources),
                "correct_paper_sources": len(matching_sources),
                "sources_with_pages": len(source_pages),
                "answer_factually_correct_0_or_1": "",
                "retrieved_evidence_relevant_0_or_1": "",
                "citations_support_claims_0_or_1": "",
                "notes": "",
            })

        except (requests.RequestException, ValueError) as error:
            print(f"\nFAILED: {error}")

            results.append({
                "test_id": test["id"],
                "question": test["question"],
                "error": str(error),
            })

            review_rows.append({
                "test_id": test["id"],
                "question": test["question"],
                "source_count": "",
                "correct_paper_sources": "",
                "sources_with_pages": "",
                "answer_factually_correct_0_or_1": "",
                "retrieved_evidence_relevant_0_or_1": "",
                "citations_support_claims_0_or_1": "",
                "notes": str(error),
            })

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    json_path = OUTPUT_DIR / f"rag_results_{timestamp}.json"
    csv_path = OUTPUT_DIR / f"rag_review_{timestamp}.csv"

    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=2, ensure_ascii=False)

    with open(
        csv_path,
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=review_rows[0].keys(),
        )
        writer.writeheader()
        writer.writerows(review_rows)

    successful = sum(
        1 for result in results
        if not result.get("error")
    )

    print("\n" + "=" * 60)
    print("EVALUATION FINISHED")
    print("=" * 60)
    print(f"Successful API requests: {successful}/{len(TEST_CASES)}")
    print(f"Detailed results: {json_path}")
    print(f"Manual review sheet: {csv_path}")
    print("\nReview evidence relevance and factual accuracy")
    print("before reporting retrieval/citation quality metrics.")


if __name__ == "__main__":
    evaluate()
