import chromadb
from config import CHROMA_PATH

# Create DB Client (Stores locally on disk)
client = chromadb.PersistentClient(path=CHROMA_PATH)

# Collection (equivalent to a table in SQL)
collection = client.get_or_create_collection(name = "gst_docs")

def add_to_vector_store(chunks_with_embeddings):
    """
    Add chunks with embeddings to chroma db.
    """

    ids = []
    embeddings = []
    documents = []
    metadatas = []

    for chunk in chunks_with_embeddings:
        ids.append(str(chunk["chunk_id"]))
        embeddings.append(chunk["embedding"])
        documents.append(chunk["text"])
        
        metadatas.append({
            "page": chunk["page"],
            "source": chunk["source"]
        })
        
    collection.add(
        ids = ids,
        embeddings = embeddings,
        documents = documents,
        metadatas = metadatas
    )




        