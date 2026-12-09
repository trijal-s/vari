"""Keyword search with BM25: ranks chunks by shared words, weighting rare words more.

Good where vector search is weak: exact terms like "roti", "salon", "GSTR-4" or "CMP-04".
"""
import re
from functools import lru_cache

from rank_bm25 import BM25Okapi

from vari.embeddings import load_chunks

STOPWORDS = {"a", "an", "the", "is", "are", "am", "i", "my", "me", "to", "of", "in", "on", "for", "and",
             "or", "do", "does", "can", "be", "it", "this", "that", "what", "how", "with", "as", "at",
             "by", "from", "have", "has", "will", "if", "so", "there", "any", "which", "who", "under"}
WORD = re.compile(r"\w+")
SPACED_LETTERS = re.compile(r"\b(?:\w ){2,}\w\b")  # "w o u l d be e x e m p t f r o m"


def stem(word: str) -> str:
    """Very light stemming, so "rotis" matches "roti" and "services" matches "service"."""
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


class Tokenizer:
    """Splits text into search words. PDF text sometimes has letters split by spaces
    ("e x e m p t f r o m"); those runs are joined and split back into known words
    ("exempt", "from") using the vocabulary of the normal text."""

    def __init__(self, texts: list[str]):
        self.vocab = {w for t in texts for w in WORD.findall(SPACED_LETTERS.sub(" ", t).lower()) if len(w) > 1}

    def segment(self, letters: str) -> list[str]:
        @lru_cache(maxsize=None)
        def best(start: int) -> tuple[int, list[str]] | None:
            if start == len(letters):
                return 0, []
            options = []
            for end in range(len(letters), start, -1):
                piece = letters[start:end]
                if piece in self.vocab or end - start == 1 and piece in "ai":
                    rest = best(end)
                    if rest is not None:
                        options.append((rest[0] + 1, [piece] + rest[1]))
            return min(options, default=None)
        found = best(0)
        return found[1] if found else [letters]

    def fix_spaced_letters(self, text: str) -> str:
        return SPACED_LETTERS.sub(lambda m: " ".join(self.segment(m.group(0).replace(" ", "").lower())), text)

    def __call__(self, text: str) -> list[str]:
        words = WORD.findall(self.fix_spaced_letters(text).lower())
        return [stem(w) for w in words if w not in STOPWORDS]


class KeywordSearch:
    def __init__(self, chunks: list[dict] | None = None):
        self.chunks = chunks or load_chunks()
        texts = [f"{c['question']} {c['answer']}" for c in self.chunks]
        self.tokenize = Tokenizer(texts)
        self.bm25 = BM25Okapi([self.tokenize(t) for t in texts])

    def search(self, question: str, k: int = 5) -> list[tuple[dict, float]]:
        scores = self.bm25.get_scores(self.tokenize(question))
        best = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
        return [(self.chunks[i], float(scores[i])) for i in best]