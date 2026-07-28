PDF_FOLDER = "knowledge/pdfs"

CHROMA_PATH = "storage/chroma_db"

CHUNK_SIZE = 500 #500 characters

CHUNK_OVERLAP = 100 # last 100 characters of the previous chunk will be included in the next chunk

TOP_K = 5 # Number of similar chunks to retrieve from the chroma db. We send these to Mistral to generate the answer.

EMBEDDING_MODEL = "all-MiniLM-L6-v2" # Model which converts text to vector embeddings.