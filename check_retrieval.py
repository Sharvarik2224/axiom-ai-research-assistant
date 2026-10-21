
from paperpilot.service import (
    retrieve_evidence,
    format_evidence,
)

questions = [
    "What is the Transformer architecture?",
    "Why does the Transformer use self-attention?",
    "How are the encoder and decoder structured?",
]

for question in questions:
    print("\n" + "=" * 70)
    print("QUESTION:", question)

    evidence = retrieve_evidence(
        question=question,
        paper_id="a639448e61be",
        top_k=2,
    )

    print("\nRETRIEVED SOURCES:")
    for item in evidence:
        print(
            f"- {item['section']}, page {item['page']}, "
            f"distance {item['distance']:.4f}"
        )

    print("\nFORMATTED EVIDENCE:")
    print(format_evidence(evidence)[:1000])
