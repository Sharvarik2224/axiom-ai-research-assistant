
"""
AXIOM — RETRIEVAL LATENCY BENCHMARK

Measures:
- Mean retrieval latency
- Median retrieval latency
- P95 retrieval latency
- P99 retrieval latency
- Minimum and maximum latency

Includes hybrid search + cross-encoder reranking.
Excludes Gemini response generation.

Run:
    python benchmark_latency.py
"""

import csv
import json
import math
import statistics
import time
from datetime import datetime
from pathlib import Path

from paperpilot.retrieval import hybrid_search


# -----------------------------------------
# CONFIGURATION
# -----------------------------------------

TOP_K = 10
REPETITIONS = 5

TRANSFORMER_ID = "a639448e61be"
RAG_ID = "62d3275b909c"

OUTPUT_DIR = Path("evaluation_results")
OUTPUT_DIR.mkdir(exist_ok=True)


# -----------------------------------------
# BENCHMARK QUESTIONS
# -----------------------------------------

QUESTIONS = [
    {
        "paper_id": TRANSFORMER_ID,
        "question": "What is self-attention?",
    },
    {
        "paper_id": TRANSFORMER_ID,
        "question": "Why does the Transformer use positional encoding?",
    },
    {
        "paper_id": TRANSFORMER_ID,
        "question": "Explain multi-head attention.",
    },
    {
        "paper_id": TRANSFORMER_ID,
        "question": "How does the Transformer encoder work?",
    },
    {
        "paper_id": TRANSFORMER_ID,
        "question": "What is scaled dot-product attention?",
    },
    {
        "paper_id": RAG_ID,
        "question": "What is retrieval-augmented generation?",
    },
    {
        "paper_id": RAG_ID,
        "question": "How does RAG combine parametric and non-parametric memory?",
    },
    {
        "paper_id": RAG_ID,
        "question": "What is the role of the dense retriever?",
    },
    {
        "paper_id": RAG_ID,
        "question": "Explain RAG-Sequence and RAG-Token.",
    },
    {
        "paper_id": RAG_ID,
        "question": "How does RAG reduce hallucinations?",
    },
]


# -----------------------------------------
# PERCENTILE CALCULATION
# -----------------------------------------

def percentile(values, p):
    """
    Nearest-rank percentile.
    For 50 measurements, P95 is the 48th
    smallest measurement.
    """
    sorted_values = sorted(values)
    position = math.ceil(p / 100 * len(sorted_values))
    return sorted_values[max(0, position - 1)]


# -----------------------------------------
# MAIN BENCHMARK
# -----------------------------------------

def main():
    print("=" * 65)
    print("AXIOM — HYBRID RETRIEVAL LATENCY BENCHMARK")
    print("=" * 65)

    print(f"\nQuestions: {len(QUESTIONS)}")
    print(f"Repetitions: {REPETITIONS}")
    print(f"Total searches: {len(QUESTIONS) * REPETITIONS}")
    print(f"Top-K: {TOP_K}")
    print("\nGemini API calls: NONE")

    # Warm up model loading and retrieval infrastructure.
    print("\nWarming up retrieval models...")

    try:
        for item in (QUESTIONS[0], QUESTIONS[5]):
            hybrid_search(
                question=item["question"],
                paper_id=item["paper_id"],
                top_k=TOP_K,
            )
    except Exception as error:
        print(f"\nWarm-up failed: {error}")
        raise

    print("Warm-up complete.\n")

    measurements = []
    timings = []
    failed = 0

    test_number = 0
    total = len(QUESTIONS) * REPETITIONS

    for repetition in range(1, REPETITIONS + 1):
        for item in QUESTIONS:
            test_number += 1

            try:
                start = time.perf_counter()

                results = hybrid_search(
                    question=item["question"],
                    paper_id=item["paper_id"],
                    top_k=TOP_K,
                )

                elapsed = time.perf_counter() - start

                # Avoid assuming the exact retrieval return shape.
                result_count = (
                    len(results)
                    if isinstance(results, (list, tuple))
                    else None
                )

                timings.append(elapsed)

                measurements.append({
                    "test": test_number,
                    "repetition": repetition,
                    "paper_id": item["paper_id"],
                    "question": item["question"],
                    "latency_seconds": round(elapsed, 4),
                    "result_count": result_count,
                    "status": "success",
                })

                print(
                    f"[{test_number:02d}/{total}] "
                    f"{elapsed:.3f}s | "
                    f"{item['question'][:50]}"
                )

            except Exception as error:
                failed += 1

                measurements.append({
                    "test": test_number,
                    "repetition": repetition,
                    "paper_id": item["paper_id"],
                    "question": item["question"],
                    "latency_seconds": None,
                    "result_count": None,
                    "status": f"failed: {error}",
                })

                print(
                    f"[{test_number:02d}/{total}] "
                    f"FAILED: {error}"
                )

    if not timings:
        print("\nNo successful measurements.")
        return

    summary = {
        "total_operations": total,
        "successful_operations": len(timings),
        "failed_operations": failed,
        "unique_questions": len(QUESTIONS),
        "top_k": TOP_K,
        "warmup_runs": 2,
        "mean_seconds": round(statistics.mean(timings), 4),
        "median_seconds": round(statistics.median(timings), 4),
        "p95_seconds": round(percentile(timings, 95), 4),
        "p99_seconds": round(percentile(timings, 99), 4),
        "min_seconds": round(min(timings), 4),
        "max_seconds": round(max(timings), 4),
        "includes_gemini": False,
    }

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    csv_path = OUTPUT_DIR / f"latency_{timestamp}.csv"
    json_path = OUTPUT_DIR / f"latency_summary_{timestamp}.json"

    with open(
        csv_path,
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=measurements[0].keys(),
        )
        writer.writeheader()
        writer.writerows(measurements)

    with open(
        json_path,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            summary,
            file,
            indent=2,
        )

    print("\n" + "=" * 65)
    print("AXIOM — FINAL LATENCY RESULTS")
    print("=" * 65)

    print(f"\nSuccessful searches: {len(timings)}/{total}")
    print(f"Failed searches: {failed}")

    print(f"\nMean latency:   {summary['mean_seconds']:.4f}s")
    print(f"Median latency: {summary['median_seconds']:.4f}s")
    print(f"P95 latency:    {summary['p95_seconds']:.4f}s")
    print(f"P99 latency:    {summary['p99_seconds']:.4f}s")
    print(f"Minimum:        {summary['min_seconds']:.4f}s")
    print(f"Maximum:        {summary['max_seconds']:.4f}s")

    print(f"\nCSV results: {csv_path}")
    print(f"JSON summary: {json_path}")

    if failed:
        print(
            "\nWARNING: Some searches failed. "
            "Do not report latency without mentioning failures."
        )

    print("\nBenchmark complete.")


if __name__ == "__main__":
    main()
