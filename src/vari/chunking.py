"""Step 2: split each GST document into one chunk per question and answer, with metadata.

Why one question + answer per chunk: FAQs already have a natural structure, and a whole Q&A
is a complete, citable unit. Fixed-size chunks would cut answers in half.
"""
import json
import re
from bisect import bisect_right
from dataclasses import asdict, dataclass
from pathlib import Path

from vari.ingest import Page, load_pdfs

INDEX = Path("data/index")

# When each document was issued. Used later to prefer newer rules when documents disagree.
DOC_DATES = {
    "gst_faq_2018.pdf": "2018-12-15",           # "updated as on 15th December, 2018" (foreword)
    "gst_rate_changes_2025.pdf": "2025-09-03",  # "Posted On: 03 SEP 2025"
    "gst_traders_faq.pdf": "2017-06-30",        # written before GST started on 1 July 2017
}

# Start of a question: "Q 31." / "Q.31:" (traders FAQ, 2018 FAQ)
Q_MARKER = re.compile(r"\bQ\s*\.?\s*(\d+)\s*[.:]")
# Start of a numbered question: "12. Why ...?" at a line start or after a sentence (2025 FAQs)
NUMBERED_MARKER = re.compile(r"(?:^|(?<=[.!?:)]\s))(\d{1,3})\.[\s.]+(?=[A-Z])", re.M)
ANSWER_LABEL = re.compile(r"\bAns\s*[.:]")
PAGE_NUMBER_LINE = re.compile(r"^\s*\d+\s*$")
# Browser print footer in the 2025 PDF: "9/9/25, 12:53 PM Press Release:... https://... 8/10"
PRINT_FOOTER = re.compile(r"\d{1,2}/\d{1,2}/\d{2},\s*\d{1,2}:\d{2}\s*[AP]M\s*Press Release.*?https?://\S+\s*\d+/\d+")


@dataclass
class Chunk:
    id: str
    source: str
    doc_date: str
    chapter: int
    question_no: int
    page: int
    question: str
    answer: str

    @property
    def text(self) -> str:
        return f"Q: {self.question}\nA: {self.answer}"


def clean(text: str) -> str:
    """Join the short PDF lines back into normal sentences."""
    return " ".join(text.split())


def join_pages(pages: list[Page]) -> tuple[str, list[int], list[int]]:
    """Join a document's pages into one text (answers can cross page breaks), removing the
    page-number line at the top of each page. Returns the text, plus where each page starts."""
    parts, starts, numbers, offset = [], [], [], 0
    for page in pages:
        lines = page.text.splitlines()
        while lines and not lines[0].strip():
            lines.pop(0)
        if lines and PAGE_NUMBER_LINE.match(lines[0]):
            lines.pop(0)  # the page number printed at the top
        body = PRINT_FOOTER.sub(" ", "\n".join(lines)) + "\n"
        starts.append(offset)
        numbers.append(page.page)
        parts.append(body)
        offset += len(body)
    return "".join(parts), starts, numbers


def page_at(position: int, starts: list[int], numbers: list[int]) -> int:
    return numbers[bisect_right(starts, position) - 1]


def find_questions(text: str) -> list[tuple[int, int, int]]:
    """(start, body start, number) of every question. A marker only counts when its number fits the
    sequence (close to the next expected number, or a restart at 1), so a stray "5. Something"
    inside an answer is not mistaken for a question. Numbered questions must also reach a "?".
    Explicit "Q 12." labels are always trusted."""
    numbered = not Q_MARKER.search(text)
    markers = NUMBERED_MARKER.finditer(text) if numbered else Q_MARKER.finditer(text)
    found, expected = [], 1
    for m in markers:
        number = int(m.group(1))
        if not numbered:  # "Q 12." is an explicit label: always a question
            found.append((m.start(), m.end(), number))
            continue
        if "?" not in text[m.end():m.end() + 500]:
            continue  # "5. Rates change." is a sentence, not a question
        if number == 1 or abs(number - expected) <= 3:
            found.append((m.start(), m.end(), number))
            expected = number + 1
    return found


def split_question_answer(block: str) -> tuple[str, str]:
    """Split one block into question and answer: at "Ans." when present, else after the first "?"."""
    label = ANSWER_LABEL.search(block)
    if label:
        return block[:label.start()], block[label.end():]
    mark = block.find("?")
    if mark != -1:
        return block[:mark + 1], block[mark + 1:]
    return block, ""


def chunk_document(source: str, pages: list[Page]) -> list[Chunk]:
    text, starts, numbers = join_pages(pages)
    date = DOC_DATES.get(source, "unknown")
    chunks, chapter, previous_no = [], 1, 0
    questions = find_questions(text)

    for i, (start, body_start, number) in enumerate(questions):
        end = questions[i + 1][0] if i + 1 < len(questions) else len(text)
        question, answer = split_question_answer(text[body_start:end])
        if number == 1 and previous_no > 0:
            chapter += 1  # numbering restarted at 1: a new chapter began
        previous_no = number
        chunk_id = f"{source.removesuffix('.pdf')}:ch{chapter}:q{number}"
        if any(c.id == chunk_id for c in chunks):
            chunk_id += f"-p{page_at(start, starts, numbers)}"  # same number twice: add the page
        chunks.append(Chunk(
            id=chunk_id,
            source=source, doc_date=date, chapter=chapter, question_no=number,
            page=page_at(start, starts, numbers),
            question=clean(question), answer=clean(answer)))
    return chunks


def chunk_all(pages: list[Page]) -> list[Chunk]:
    by_source: dict[str, list[Page]] = {}
    for page in pages:
        by_source.setdefault(page.source, []).append(page)
    return [c for source, doc_pages in by_source.items() for c in chunk_document(source, doc_pages)]


def save(chunks: list[Chunk], path: Path = INDEX / "chunks.jsonl") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    chunks = chunk_all(load_pdfs())
    save(chunks)
    for source in sorted({c.source for c in chunks}):
        doc = [c for c in chunks if c.source == source]
        words = [len(c.text.split()) for c in doc]
        print(f"{source}: {len(doc)} chunks, {max(c.chapter for c in doc)} chapter(s), "
              f"avg {sum(words) // len(words)} words, longest {max(words)} words")
    longest = max(chunks, key=lambda c: len(c.text.split()))
    print(f"\nLongest chunk: {longest.id} (page {longest.page}), {len(longest.text.split())} words")
    for chunk in chunks[:1] + chunks[-1:]:
        print(f"\n--- {chunk.id} (page {chunk.page}, {chunk.doc_date}) ---\n{chunk.text[:400]}")
    print(f"\nSaved {len(chunks)} chunks to {INDEX / 'chunks.jsonl'}")