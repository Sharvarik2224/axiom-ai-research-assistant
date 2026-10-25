
"""
AXIOM — PHASE 9.3
Retrieval Quality Diagnostics

Uses the existing FastAPI /ask endpoint.
Does not modify papers, embeddings, or ChromaDB.
"""

import json
from pathlib import Path

import requests

API_URL = "http://127.0.0.1:8000"
PAPER_ID = "a639448e61be"

TESTS = [
    {
        "name": "Original question",
        "question": "Why does the Transformer use positional encoding?",
        "top_k": 5,
    },
    {
        "name": "More retrieved passages",
        "question": "Why does the Transformer use positional encoding?",
        "top_k": 10,
    },
    {
        "name": "Expanded research query",
        "question": (
            "According to section 3.5 Positional Encoding "
            "of Attention Is All You Need, why are positional "
            "encodings added to token embeddings, and how "
            "do they provide sequence order information "
            "without recurrence or convolution?"
        ),
        "top_k": 10,
    },
]


def main():
    results = []

    print("=" * 65)
    print("AXIOM — RETRIEVAL DIAGNOSTICS")
    print("=" * 65)

    try:
        response = requests.get(
            f"{API_URL}/health",
            timeout=10,
        )
        response.raise_for_status()
        print("\nBackend: CONNECTED")
    except requests.RequestException as error:
        print(f"\nBackend unavailable: {error}")
        return

    for test in TESTS:
        print(f"\n{'=' * 65}")
        print(f"TEST: {test['name']}")
        print(f"TOP_K: {test['top_k']}")
        print(f"QUESTION: {test['question']}")
        print("=" * 65)

        try:
            response = requests.post(
                f"{API_URL}/ask",
                json={
                    "paper_id": PAPER_ID,
                    "question": test["question"],
                    "top_k": test["top_k"],
                },
                timeout=180,
            )
            response.raise_for_status()

            data = response.json()
            answer = str(data.get("answer") or "")
            sources = data.get("sources") or []

            relevant_candidates = []

            for index, source in enumerate(sources, start=1):
                content = str(source.get("text") or "")
                content_lower = content.lower()

                # A simple diagnostic signal, not a
                # ground-truth relevance judgment.
                has_positional = (
                    "positional encod" in content_lower
                )
                has_order = (
                    "order" in content_lower
                    or "position" in content_lower
                )

                if has_positional:
                    relevant_candidates.append(index)

                print(
                    f"\nSOURCE {index} | "
                    f"Page {source.get('page', 'N/A')} | "
                    f"Positional encoding: {has_positional} | "
                    f"Position/order: {has_order}"
                )
                print(content[:500].replace("\n", " "))

            print("\nANSWER:")
            print(answer[:2500])

            print("\nDIAGNOSTICS:")
            print("Source count:", len(sources))
            print(
                "Potentially relevant source positions:",
                relevant_candidates,
            )

            results.append({
                "test": test["name"],
                "question": test["question"],
                "top_k": test["top_k"],
                "answer": answer,
                "sources": sources,
                "keyword_matching_source_ranks":
                    relevant_candidates,
            })

        except requests.RequestException as error:
            print("\nERROR:", error)
            results.append({
                "test": test["name"],
                "error": str(error),
            })

    output_dir = Path("evaluation_results")
    output_dir.mkdir(exist_ok=True)

    output_file = (
        output_dir / "retrieval_diagnostics.json"
    )

    with open(
        output_file,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            results,
            file,
            indent=2,
            ensure_ascii=False,
        )

    print("\n" + "=" * 65)
    print("DIAGNOSTICS COMPLETED")
    print("Results saved to:", output_file)
    print("=" * 65)


if __name__ == "__main__":
    main()
