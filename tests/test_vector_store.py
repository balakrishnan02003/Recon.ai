from rag.pdf_loader import load_pdf
from rag.chunker import create_chunks
from rag.embeddings import create_embeddings
from rag.vector_store import add_to_vector_store
from rag.retriever import search
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")

pages = load_pdf("knowledge_base/pdfs/mock_cgst_act.pdf")

chunks = create_chunks(pages)

embedded_chunks = create_embeddings(chunks)

add_to_vector_store(embedded_chunks)

query = "What is blocked credit?"
query_embedding = model.encode(query)

results = search(query_embedding)

print(results["documents"])

