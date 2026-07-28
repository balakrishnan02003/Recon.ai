from rag.pdf_loader import load_pdf
from rag.chunker import create_chunks
from rag.bm25_search import BM25Retriever

pages = load_pdf("knowledge_base/pdfs/mock_cgst_act.pdf")

chunks = create_chunks(
    pages,
    chunk_size=100,
    overlap=20
)

bm25 = BM25Retriever(chunks)

results = bm25.search(
    "blocked credit motor vehicle"
)

for result in results:
    print("\nScore:", result["score"])
    print("Page:", result["page"])
    print(result["text"])