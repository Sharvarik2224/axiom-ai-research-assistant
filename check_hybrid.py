
from paperpilot.documents import list_papers
from paperpilot.service import retrieve_evidence

papers = list_papers()

print("\nINDEXED PAPERS")
for i, paper in enumerate(papers, 1):
    print(f"{i}. {paper['title']}")

choice = int(input("\nSelect paper number: ")) - 1

if choice < 0 or choice >= len(papers):
    raise ValueError("Invalid paper number.")

paper = papers[choice]

question = input("\nEnter your research question: ").strip()

results = retrieve_evidence(
    question=question,
    paper_id=paper["paper_id"],
    top_k=5,
)

print("\nHYBRID RETRIEVAL RESULTS")

for i, source in enumerate(results, 1):
    print(f"\nSource {i}")
    print("Paper:", source["title"])
    print("Page:", source["page"])
    print("Section:", source["section"])
    print("Rerank score:", round(source["rerank_score"], 4))
    print("Text:", source["text"][:400])
    print("-" * 60)
