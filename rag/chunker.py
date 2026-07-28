from config import CHUNK_SIZE, CHUNK_OVERLAP

def chunk_text(text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """
    Split text into overlapping chunks.

    Returns:
    [
        "chunk 1",
        "chunk 2"
    ]
    """

    chunks = []

    start = 0

    while start < len(text):
        end = start + chunk_size

        chunk = text[start:end]

        chunks.append(chunk)

        start += (chunk_size - overlap)

    return chunks


def create_chunks(pages, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """
    Convert page-wise text into chunks.

    Returns:
    [
        {
            "page": 1,
            "chunk_id": 1,
            "text": "..."
        }
    ]
    """

    all_chunks = []

    for page in pages:

        page_chunks = chunk_text(
            page["text"],
            chunk_size,
            overlap
        )

        for i, chunk in enumerate(page_chunks):
            chunk_id = f"page_{page['page']}_chunk_{i}"

            all_chunks.append(
                {
                    "chunk_id": chunk_id,
                    "page": page["page"],
                    "text": chunk
                }
            )

            chunk_id += 1

    return all_chunks