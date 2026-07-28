from sentence_transformers import SentenceTransformer

from rag.pdf_loader import load_pdf
from rag.chunker import create_chunks
from rag.embeddings import create_embeddings
from rag.vector_store import add_to_vector_store
from rag.retriever import search
from rag.llm import generate_answer

# Embedding model
model = SentenceTransformer("all-MiniLM-L6-v2")

# 1. Load PDF
pages = load_pdf("knowledge_base/pdfs/mock_cgst_act.pdf")

# 2. Chunk
chunks = create_chunks(pages)

# 3. Embed
embedded_chunks = create_embeddings(chunks)

# 4. Store in ChromaDB
add_to_vector_store(embedded_chunks)

# ---------------------------
# USER QUERY
# ---------------------------

question = "What are blocked credits?"

query_embedding = model.encode(question)

# 5. Retrieve relevant chunks
results = search(query_embedding, top_k=3)

# Chroma returns nested list, like, [["chunk1 text", "chunk2 text"..]]. So, we use [0] index
docs = results["documents"][0]

context = "\n\n".join(docs)

# 6. Generate answer using Ollama
answer = generate_answer(question, context)

print("\n--- ANSWER ---\n")
print(answer)