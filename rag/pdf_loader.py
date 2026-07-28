import fitz  # package: pymupdf. Import name: fitz


def load_pdf(file_path):
    """
    Load a PDF file and extract its text page by page.

    Returns:
    [
        {
            "page": 1,
            "text": "Page text..."
        },
        ...
    ]
    """

    pages = []

    document = fitz.open(file_path) # contains no. of pages, pag objects, text, images etc..

    for page_num in range(len(document)):
        page = document.load_page(page_num)
        text = page.get_text()

        pages.append(
            {
                "page": page_num + 1,
                "text": text.strip() # strip removes \n kinda characters
            }
        )

    document.close()

    return pages


if __name__ == "__main__": # run the code below only if this file is executed directly.
    pdf_path = "knowledge/pdfs/mock_cgst_act.pdf"

    pages = load_pdf(pdf_path)

    print("Total Pages:", len(pages))
    print("\nPage 1 Text:\n")
    print(pages[0]["text"])