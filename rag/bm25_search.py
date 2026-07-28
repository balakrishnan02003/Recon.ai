from config import TOP_K
from rank_bm25 import BM25Okapi
import re

# This removes special character along with words.
# Else, it will be consider "vehicle" and "vehicle." as 2 different words.
def tokenize(text):
    return re.findall(r"\b\w+\b", text.lower()) 
    

class BM25Retriever:

    # Takes a list of document chunks from the pdf
    # Tokenizes each chunk by splitting on whitespace

    def __init__(self,chunks):
        self.chunks = chunks

        tokenized_chunks = [
            chunk["text"].lower().split()
            for chunk in chunks
        ]
        # BM25Okapi(tokenized_chunks), processes all your chunks and internally computes: 
        # 1. Term Frequency: How many times each word appears in each chunk
        # 2. Document Frequency: How many chunk contain each word across the entire collection
        # 3. Rate words gets higher score. (eg. "gst" in 45/100 chunks - medium score; "invoice" in 12/100 chunks- high; "the" in 100/100 - nearly zero score)
        self.bm25 = BM25Okapi(tokenized_chunks)

    # Tokenizes the user's query
    # Calculates BM25 relevance score for each chunk
    # Ranks chunks by score (highest first)
    # Returns top 5 most relevant chunks with metadata
    def search(self,query,top_k=TOP_K):
        tokenized_query = query.lower().split()
        scores = self.bm25.get_scores(tokenized_query)

        ranked_indices = sorted(
            range(len(scores)),
            key=lambda i:scores[i],
            reverse=True
        )[:top_k]

        results = []

        for idx in ranked_indices:
            results.append({
                "chunk_id":self.chunks[idx]["chunk_id"],
                "text": self.chunks[idx]["text"],
                "page": self.chunks[idx]["page"],
                "score": scores[idx]
            })

        return results


