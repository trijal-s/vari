"""Answer GST questions from retrieved chunks, with citations."""
import os
import re
import sys
from dataclasses import dataclass

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

from vari.freshness import FreshSearch, field

load_dotenv()

MIN_SCORE = float(os.getenv("MIN_RERANK_SCORE", "-5.0"))  # tuned for MiniLM reranker
TOP_K = 5
NOT_FOUND = "I couldn't find this in my GST documents."
DISCLAIMER = (
    "Based on official GST FAQs (2017, 2018 and 2025). Rules may have changed since; "
    "please confirm with a GST practitioner before acting."
)
SOURCE_NAMES = {
    "gst_faq_2018.pdf": "GST FAQ (CBIC, Dec 2018)",
    "gst_rate_changes_2025.pdf": "GST rate changes FAQ (Sep 2025)",
    "gst_traders_faq.pdf": "GST FAQ for traders (2017)",
}

PROMPT_V1 = f"""You are Vari, a GST helper for small shop owners in India.

Rules:
1. Answer ONLY from the numbered sources. Never use outside knowledge.
2. After each fact, cite its source number in square brackets, like [1] or [2][3].
3. If the sources do not answer the question, reply with exactly: "{NOT_FOUND}"
4. If sources disagree, follow the one with the newer date and say briefly that the rule changed.
5. If a source says a rule is not yet in force, or gives a start date, mention it.
6. Use plain, simple English and short sentences. Explain terms like ITC in a few words.
7. Keep it under 120 words."""

PROMPT_V2 = f"""You are Vari, a GST helper for small shop owners in India.

Rules:
1. Start with a direct answer to the question in the first sentence: yes, no, it depends, or the number asked for.
2. Answer ONLY from the numbered sources. Do not add facts, definitions, numbers or advice that are not in them.
3. After each fact, cite its source number in square brackets, like [1] or [2][3].
4. If the sources do not answer the question, reply with exactly: "{NOT_FOUND}"
5. If sources disagree, follow the newer document. Say what the newer FAQ says and what the older one said,
   naming their dates. Do not say when a rule changed unless a source states it.
6. If a source says a rule is not yet in force, say that clearly. Never present it as already applying.
7. Connect the rule to the user's situation only when the sources support it
   (for example, that repair work counts as a service).
8. Read informal or misspelled questions for their meaning. Never repeat the user's broken wording.
9. Use plain, simple English and short sentences. Keep it under 120 words."""

PROMPTS = {"v1": PROMPT_V1, "v2": PROMPT_V2}
PROMPT_VERSION = os.getenv("PROMPT_VERSION", "v1")


@dataclass
class Answer:
    text: str
    cited: list[str]
    retrieved: list[str]
    refused: bool
    top_score: float


def build_llm():
    model = os.getenv("CHAT_MODEL", "google_genai:gemini-3.8-flash")
    kwargs = {}
    if model.startswith("google_genai"):
        kwargs.update(api_key=os.getenv("GEMINI_API_KEY"), timeout=60, max_retries=2)
    else:
        kwargs["temperature"] = 0
    llm = init_chat_model(model, **kwargs)
    fallback = os.getenv("FALLBACK_MODEL")
    if fallback:
        llm = llm.with_fallbacks([init_chat_model(fallback, temperature=0)])
    return llm


def text_of(message) -> str:
    content = message.content
    if isinstance(content, list):  # some models return a list of parts
        content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
    return content.strip()


def format_sources(hits) -> str:
    blocks = []
    for n, (chunk, _) in enumerate(hits, start=1):
        name = SOURCE_NAMES.get(field(chunk, "source"), field(chunk, "source"))
        blocks.append(
            f"[{n}] {name}, dated {field(chunk, 'doc_date')}\n"
            f"Q: {field(chunk, 'question')}\nA: {field(chunk, 'answer')}"
        )
    return "\n\n".join(blocks)


class Vari:
    def __init__(self, prompt_version: str | None = None):
        self.prompt_version = prompt_version or PROMPT_VERSION
        self.system_prompt = PROMPTS[self.prompt_version]
        self.search = FreshSearch()
        self.llm = build_llm()

    def ask(self, question: str) -> Answer:
        hits = self.search.search(question, k=TOP_K)
        ids = [field(c, "id") for c, _ in hits]
        top = hits[0][1] if hits else float("-inf")

        if top < MIN_SCORE:  # not confident: don't call the LLM at all
            return Answer(NOT_FOUND, [], ids, True, top)

        messages = [
            ("system", getattr(self, "system_prompt", PROMPT_V1)),
            ("human", f"Sources:\n\n{format_sources(hits)}\n\nQuestion: {question}"),
        ]
        text = text_of(self.llm.invoke(messages))
        numbers = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text)})
        cited = [ids[n - 1] for n in numbers if 1 <= n <= len(ids)]
        refused = NOT_FOUND.lower() in text.lower()
        return Answer(text, cited, ids, refused, top)


if __name__ == "__main__":
    question = " ".join(sys.argv[1:])
    vari = Vari()
    result = vari.ask(question)
    print(f"\n{result.text}\n")
    if not result.refused:
        print(DISCLAIMER)
    print(f"\n[prompt {vari.prompt_version} | top score {result.top_score:.2f} | refused: {result.refused}]")
    for cid in result.cited:
        chunk = vari.search.by_id[cid]
        print(f"  cited {cid}: {field(chunk, 'question')[:90]}")