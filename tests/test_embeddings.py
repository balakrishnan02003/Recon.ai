from rag.pdf_loader import load_pdf
from rag.chunker import create_chunks
from rag.embeddings import create_embeddings

pages = load_pdf(
    "knowledge_base/pdfs/mock_cgst_act.pdf"
)

chunks = create_chunks(pages, chunk_size = 50, overlap = 10)

embedded_chunks = create_embeddings(chunks)
print(embedded_chunks[0]["text"])
print()

print("Embedding length:")
print(len(embedded_chunks[0]["embedding"]))

