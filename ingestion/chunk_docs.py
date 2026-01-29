from langchain.text_splitter import RecursiveCharacterTextSplitter
from pathlib import Path

text = Path("../data/manuals/full_text.txt").read_text(encoding="utf-8", errors="ignore")

splitter = RecursiveCharacterTextSplitter(
    chunk_size=500,
    chunk_overlap=80
)

chunks = splitter.split_text(text)

Path("../data/manuals/chunks.txt").write_text(
    "\n\n".join(chunks),
    encoding="utf-8",
    errors="ignore"
)

print(f"Created {len(chunks)} chunks.")