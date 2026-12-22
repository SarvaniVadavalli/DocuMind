def chunk_pages(
    filename: str,
    pages: list[dict],
    chunk_size: int = 1000,
    overlap: int = 200,
) -> list[dict]:
    """Split each page's text into overlapping chunks without crossing page boundaries."""
    step = chunk_size - overlap
    chunks = []

    for page_item in pages:
        page_num = page_item["page"]
        text = page_item["text"]

        if not text.strip():
            continue

        start = 0
        chunk_index = 1
        while start < len(text):
            chunk_text = text[start : start + chunk_size].strip()
            if chunk_text:
                chunks.append(
                    {
                        "chunk_id": f"{filename}-p{page_num}-c{chunk_index}",
                        "filename": filename,
                        "page": page_num,
                        "text": chunk_text,
                    }
                )
                chunk_index += 1

            if start + chunk_size >= len(text):
                break
            start += step

    return chunks
