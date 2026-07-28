def hybrid_search(bm25_results,vector_results,top_k=5,bm25_weight=0.5,vector_weight=0.5):

    combined = {}

    # BM25
    for result in bm25_results:

        chunk_id = result["chunk_id"]

        combined[chunk_id] = {
            "chunk_id": chunk_id,
            "text": result["text"],
            "page": result["page"],
            "bm25_score": result["score"],
            "vector_score": 0
        }

    # Vector
    for result in vector_results:

        chunk_id = result["chunk_id"]

        if chunk_id not in combined:

            combined[chunk_id] = {
                "chunk_id": chunk_id,
                "text": result["text"],
                "page": result["page"],
                "bm25_score": 0,
                "vector_score": result["score"]
            }

        else:
            combined[chunk_id]["vector_score"] = result["score"]

    combined = list(combined.values())

    max_bm25 = max(
        item["bm25_score"]
        for item in combined
    )

    max_vector = max(
        item["vector_score"]
        for item in combined
    )

    for item in combined:

        # Normalizing the bm25 and vector values. So, the resultant will be b/w 0 to 1.
        bm25 = (
            item["bm25_score"] / max_bm25
            if max_bm25 > 0 else 0
        )

        vector = (
            item["vector_score"] / max_vector
            if max_vector > 0 else 0
        )

        item["final_score"] = (bm25_weight * bm25 + vector_weight * vector)

    combined.sort(
        key=lambda x: x["final_score"],
        reverse=True
    )

    return combined[:top_k]