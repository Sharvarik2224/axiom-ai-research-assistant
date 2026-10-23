
from paperpilot.ingest import parse_pdf

pdf_path = "data/papers/attention.pdf"

paper_id, title, paragraphs = parse_pdf(pdf_path)

print("\n===== PAPER INFORMATION =====")
print("Paper ID:", paper_id)
print("Title:", title)
print("Total paragraphs:", len(paragraphs))

print("\n===== DETECTED SECTIONS =====")
sections = list(dict.fromkeys(p[1] for p in paragraphs))

for section in sections:
    print("-", section)

print("\n===== FIRST 5 PARAGRAPHS =====")

for index, (text, section, page) in enumerate(
    paragraphs[:5], start=1
):
    print(f"\nParagraph {index}")
    print("Section:", section)
    print("Page:", page)
    print("Text:", text[:400])
    print("-" * 50)
