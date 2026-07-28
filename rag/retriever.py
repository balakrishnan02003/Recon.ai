from rag.vector_store import collection
from config import TOP_K

def search(query_embedding, top_k = TOP_K):
    # collection.query() does:
    # load all stored embedding, Calculate distance b/w query_embedding and every single stored embedding
    # Sort by distance (lowest distance - most similar; highest distance - least similar) and return top_n.
    results = collection.query(
        query_embeddings = [query_embedding],
        n_results = top_k
    )

    formatted = []
    for i in range(len(results["ids"][0])):
        formatted.append({
            "chunk_id": results["ids"][0][i],
            "text": results["documents"][0][i],
            "page": results["metadatas"][0][i]["page"],
            "score": 1-results["distances"][0][i] # convert distance to simiarlity
        })
    return formatted