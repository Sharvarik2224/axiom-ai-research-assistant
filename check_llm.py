
from paperpilot.llm import answer_question

question = "How does the Transformer architecture work?"

print("\n===== PAPERPILOT AI TEST =====")
print("Question:", question)

result = answer_question(
    question=question,
    paper_id="a639448e61be",
    top_k=4,
)

print("\n===== GENERATED ANSWER =====")
print(result["answer"])

print("\n===== RETRIEVED SOURCES =====")

for i, source in enumerate(result["sources"], start=1):
    print(
        f"Source {i}: "
        f"{source['title']} | "
        f"Page {source['page']} | "
        f"Section {source['section']}"
    )
