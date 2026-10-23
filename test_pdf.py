
import fitz

pdf_path = "data/papers/attention.pdf"

document = fitz.open(pdf_path)

print("Total pages:", len(document))

first_page = document[0]

text = first_page.get_text()

print("\nFIRST PAGE TEXT:\n")
print(text[:1500])

document.close()
