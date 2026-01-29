import fitz  # pymupdf
from pathlib import Path

pdf_path = Path("../data/manuals/router_manual.pdf")

doc = fitz.open(pdf_path)
texts = []

for page in doc:
    texts.append(page.get_text())

full_text = "\n".join(texts)

out = Path("../data/manuals/full_text.txt")
out.write_text(full_text, encoding="utf-8")

print("Saved extracted text.")