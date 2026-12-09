"""Step 1: load the GST PDFs and look at what's actually inside them."""
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

RAW = Path("data/raw")


@dataclass
class Page:
    source: str  # file name
    page: int    # page number, starting at 1
    text: str


def load_pdfs(folder: Path = RAW) -> list[Page]:
    pages = []
    for pdf in sorted(folder.glob("*.pdf")):
        reader = PdfReader(pdf)
        for number, page in enumerate(reader.pages, start=1):
            pages.append(Page(pdf.name, number, page.extract_text() or ""))
    return pages


if __name__ == "__main__":
    pages = load_pdfs()
    documents: dict[str, list[Page]] = {}
    for page in pages:
        documents.setdefault(page.source, []).append(page)

    for name, doc_pages in documents.items():
        words = sum(len(p.text.split()) for p in doc_pages)
        empty = sum(1 for p in doc_pages if len(p.text.strip()) < 50)
        print(f"{name}: {len(doc_pages)} pages, {words:,} words, {empty} nearly empty pages")

    for name, doc_pages in documents.items():
        sample = next((p for p in doc_pages if len(p.text) > 500), None)
        if sample:
            print(f"\n--- Sample: {name}, page {sample.page} ---\n")
            print(sample.text[:1200])
    big = documents["gst_faq_2018.pdf"]
    print("\n--- gst_faq_2018.pdf, page 40 ---\n")
    print(big[39].text[:1500])