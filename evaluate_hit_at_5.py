
"""
AXIOM — HIT@5 / HIT@10 EVALUATION

Measures whether the top retrieved passages contain
a manually identified evidence page.

Important:
Page matching is a proxy for relevance.
Review the returned text before reporting a final metric.

Run:
    python evaluate_hit_at_5.py

No Gemini API calls.
No changes to PDFs or ChromaDB.
"""

import csv
import json
from pathlib import Path
from datetime import datetime

from paperpilot.retrieval import hybrid_search


TRANSFORMER = "a639448e61be"
RAG = "62d3275b909c"

OUTPUT = Path("evaluation_results")
OUTPUT.mkdir(exist_ok=True)


# Evidence pages observed in previous evaluations.
# Verify these against the original PDFs before
# treating the metric as a final benchmark.

TEST_CASES = [
    {
        "id": "T01",
        "paper_id": TRANSFORMER,
        "question": "What is self-attention in the Transformer?",
        "expected_pages": [5],
    },
    {
        "id": "T02",
        "paper_id": TRANSFORMER,
        "question": "Why does the Transformer use positional encoding?",
        "expected_pages": [6],
    },
    {
        "id": "T03",
        "paper_id": TRANSFORMER,
        "question": "How are Transformer encoder layers structured?",
        "expected_pages": [3],
    },
    {
        "id": "T04",
        "paper_id": TRANSFORMER,
        "question": "How does masked self-attention work in the decoder?",
        "expected_pages": [3],
    },
    {
        "id": "T05",
        "paper_id": TRANSFORMER,
        "question": "What is the advantage of self-attention for long-range dependencies?",
        "expected_pages": [2],
    },
    {
        "id": "T06",
        "paper_id": RAG,
        "question": "How does RAG combine parametric and non-parametric memory?",
        "expected_pages": [2],
    },
    {
        "id": "T07",
        "paper_id": RAG,
        "question": "What does Dense Passage Retriever provide to the generator?",
        "expected_pages": [2],
    },
    {
        "id": "T08",
        "paper_id": RAG,
        "question": "What is the difference between RAG-Sequence and RAG-Token?",
        "expected_pages": [2, 3],
    },
    {
        "id": "T09",
        "paper_id": RAG,
        "question": "How can RAG update knowledge using a new retrieval index?",
        "expected_pages": [8, 9],
    },
    {
        "id": "T10",
        "paper_id": RAG,
        "question": "How is RAG evaluated on open-domain question answering?",
        "expected_pages": [5],
    },
]


def normalize_results(raw):
    """Handle common retrieval result formats."""

    if isinstance(raw, list):
        return raw

    if isinstance(raw, tuple):
        return list(raw)

    if isinstance(raw, dict):
        for key in ("sources", "results", "chunks", "documents"):
            value = raw.get(key)
            if isinstance(value, list):
                return value

    raise TypeError(
        f"Unexpected hybrid_search result type: {type(raw)}. "
        "Inspect retrieval.py and adjust normalize_results."
    )


def extract_page(item):
    """Read page metadata from a retrieved result."""

    if not isinstance(item, dict):
        return None

    page = item.get("page")

    if page is None:
        metadata = item.get("metadata", {})
        if isinstance(metadata, dict):
            page = metadata.get("page")

    try:
        return int(page)
    except (TypeError, ValueError):
        return None


def extract_text(item):
    """Read passage text where available."""

    if not isinstance(item, dict):
        return str(item)

    for key in ("text", "content", "document"):
        value = item.get(key)
        if isinstance(value, str):
            return value

    return ""


def evaluate():
    rows = []

    print("=" * 65)
    print("AXIOM — HIT@5 AND HIT@10 EVALUATION")
    print("=" * 65)

    for case in TEST_CASES:

        print(f"\nTEST {case['id']}")
        print("Question:", case["question"])
        print("Expected evidence pages:", case["expected_pages"])

        try:
            raw = hybrid_search(
                question=case["question"],
                paper_id=case["paper_id"],
                top_k=10,
            )

            results = normalize_results(raw)

            if results and not isinstance(results[0], dict):
                raise TypeError(
                    "Retrieved items are not dictionaries. "
                    "Inspect the retrieval return format."
                )

            pages = [extract_page(item) for item in results]

            top5 = pages[:5]
            top10 = pages[:10]

            expected = set(case["expected_pages"])

            hit5 = any(page in expected for page in top5)
            hit10 = any(page in expected for page in top10)

            print("Top 5 pages:", top5)
            print("Top 10 pages:", top10)
            print("Page Hit@5:", "YES" if hit5 else "NO")
            print("Page Hit@10:", "YES" if hit10 else "NO")

            if hit5:
                print("MATCHED EVIDENCE PREVIEW:")
                for item in results[:5]:
                    if extract_page(item) in expected:
                        print(extract_text(item)[:350])
                        break

            rows.append({
                "test_id": case["id"],
                "question": case["question"],
                "expected_pages": case["expected_pages"],
                "top5_pages": top5,
                "top10_pages": top10,
                "page_hit_at_5": int(hit5),
                "page_hit_at_10": int(hit10),
                "passage_relevance_verified": "",
                "notes": "",
            })

        except Exception as error:
            print("ERROR:", error)
            rows.append({
                "test_id": case["id"],
                "question": case["question"],
                "expected_pages": case["expected_pages"],
                "top5_pages": [],
                "top10_pages": [],
                "page_hit_at_5": None,
                "page_hit_at_10": None,
                "passage_relevance_verified": "",
                "notes": str(error),
            })

    successful = [
        row for row in rows
        if row["page_hit_at_5"] is not None
    ]

    print("\n" + "=" * 65)
    print("AXIOM — EVALUATION RESULTS")
    print("=" * 65)

    print("Successful evaluations:", len(successful), "/", len(rows))

    if successful:
        hits5 = sum(row["page_hit_at_5"] for row in successful)
        hits10 = sum(row["page_hit_at_10"] for row in successful)

        score5 = hits5 / len(successful) * 100
        score10 = hits10 / len(successful) * 100

        print(f"Page Hit@5: {score5:.2f}% ({hits5}/{len(successful)})")
        print(f"Page Hit@10: {score10:.2f}% ({hits10}/{len(successful)})")
    else:
        print("No valid results to score.")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    json_file = OUTPUT / f"hit_at_5_{timestamp}.json"
    csv_file = OUTPUT / f"hit_at_5_{timestamp}.csv"

    with open(json_file, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)

    with open(
        csv_file,
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as f:
        fields = list(rows[0].keys())
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print("\nJSON saved:", json_file)
    print("CSV saved:", csv_file)

    print("\nIMPORTANT:")
    print("These scores measure matching evidence PAGES.")
    print("They do not automatically prove passage relevance.")
    print("Review matched passages and verify ground-truth pages.")
    print("=" * 65)


if __name__ == "__main__":
    evaluate()
