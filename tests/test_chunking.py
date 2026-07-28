from rag.pdf_loader import load_pdf
from rag.chunker import create_chunks

pages = load_pdf(
    "knowledge_base/pdfs/mock_cgst_act.pdf"
)

chunks = create_chunks(pages,chunk_size=50,overlap=10)

for chunk in chunks:
    print(chunk)
    print("-" * 50)