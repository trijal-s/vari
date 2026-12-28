"""Small HTTP API so the chat widget (web/) can talk to Vari.

Run from the repo root:
    $env:PYTHONPATH = "src"
    uvicorn vari.api:app --port 8000
Then open http://localhost:8000
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from vari.answer import DISCLAIMER, SOURCE_NAMES, Vari
from vari.freshness import field

WEB = Path(__file__).resolve().parents[2] / "web"

app = FastAPI(title="Vari API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["POST"], allow_headers=["*"])

_vari = None


def get_vari() -> Vari:
    global _vari
    if _vari is None:  # load models once, on the first question
        _vari = Vari()
    return _vari


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=500)


@app.post("/ask")
def ask(body: Question):
    vari = get_vari()
    result = vari.ask(body.question)
    sources = []
    for n, cid in enumerate(result.retrieved, start=1):
        if cid in result.cited:
            c = vari.search.by_id[cid]
            sources.append({
                "n": n,
                "name": SOURCE_NAMES.get(field(c, "source"), field(c, "source")),
                "question": field(c, "question"),
                "snippet": field(c, "answer")[:280],
            })
    return {
        "answer": result.text,
        "refused": result.refused,
        "sources": sources,
        "disclaimer": None if result.refused else DISCLAIMER,
    }


# Serve the demo page and widget at http://localhost:8000
app.mount("/", StaticFiles(directory=WEB, html=True), name="web")