from pathlib import Path
import re
import sys

import pymupdf


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def main() -> None:
    if len(sys.argv) != 3:
        print('Usage: python find_in_pdf.py <pdf_path> "<phrase>"')
        return

    pdf_path = Path(sys.argv[1])
    phrase = normalize(sys.argv[2])

    if not phrase:
        print("Please provide a non-empty search phrase.")
        return

    if not pdf_path.is_file():
        print(f"File not found: {pdf_path}")
        return

    try:
        doc = pymupdf.open(pdf_path)
    except Exception:
        print(f"Could not read PDF file: {pdf_path}")
        return

    has_any_text = False
    matches = []
    phrase_lower = phrase.lower()

    with doc:
        for page_num, page in enumerate(doc, start=1):
            text = normalize(page.get_text("text", sort=True))
            if text:
                has_any_text = True
            idx = text.lower().find(phrase_lower)
            if idx != -1:
                start = max(0, idx - 40)
                end = min(len(text), idx + len(phrase) + 80)
                matches.append((page_num, text[start:end]))

    if not has_any_text:
        print("PDF contains no extractable text.")
        return

    if not matches:
        print(f'No matches found for "{phrase}".')
        return

    for page_num, snippet in matches:
        print(f"Page {page_num}: {snippet}")


if __name__ == "__main__":
    main()
