from pathlib import Path
from rag.pdf_loader import load_pdf
from rag.chunker import create_chunks
from rag.embeddings import create_embeddings
from rag.vector_store import add_to_vector_store

PDF_FOLDER = "knowledge/pdfs"

# Document Ingestion Pipeline (runs when PDFs are added)
def ingest_pdf(pdf_path):
    print(f"Ingesting: {pdf_path}")
    pages = load_pdf(pdf_path)
    chunks = create_chunks(pages)
    embedded_chunks = create_embeddings(chunks)
    add_to_vector_store(embedded_chunks)
    print("Done\n")

if __name__ == "__main__":
    pdf_files = Path(PDF_FOLDER).glob("*.pdf") # glob is a file pattern matcher

    for pdf_file in pdf_files:
        ingest_pdf(str(pdf_file))


