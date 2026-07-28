from sentence_transformers import SentenceTransformer

# Load the model once
model = SentenceTransformer("all-MiniLM-L6-v2")


def create_embeddings(chunks):
    """
    Add embeddings to chunks.

    Returns:
    [
        {
            "chunk_id": 1,
            "page": 1,
            "text": "...",
            "embedding": [...]
        }
    ]
    """

    texts = [chunk["text"] for chunk in chunks] # Create a list of texts for the embedding model.

    embeddings = model.encode(texts) # Each sentence is converted into a 384-dimensional vector.

    result = []

    for chunk, embedding in zip(chunks, embeddings):

        result.append(
            {
                "chunk_id": chunk["chunk_id"],
                "page": chunk["page"],
                "text": chunk["text"],
                "embedding": embedding.tolist() # models.encode returns Numpy arrays, which are not JSON serializable. Convert to list for JSON serialization.
            }
        )

    return result

def embed_query(text):
    embedding = model.encode([text])
    return embedding[0].tolist()
