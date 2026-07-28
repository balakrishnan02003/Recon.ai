from rag.pdf_loader import load_pdf
from rag.chunker import create_chunks
from rag.embeddings import embed_query
from rag.bm25_search import BM25Retriever
from rag.retriever import search
from rag.hybrid_search import hybrid_search

question = "blocked credit motor vehicle"

pages = load_pdf("knowledge_base/pdfs/mock_cgst_act.pdf")
chunks = create_chunks(pages)
bm25 = BM25Retriever(chunks)

bm25_results = bm25.search(question)

query_embedding = embed_query(question)
vector_results = search(query_embedding)

results = hybrid_search(bm25_results,vector_results)

for r in results:
    print(r["final_score"])
    print("Page:",r["page"])
    print(r["text"])