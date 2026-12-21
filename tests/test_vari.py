from types import SimpleNamespace

from vari.answer import NOT_FOUND, Vari
from vari.freshness import prefer_newer
from vari.keyword import stem


def chunk(cid, source="gst_faq_2018.pdf", date="2018-12-15"):
    return {"id": cid, "source": source, "doc_date": date, "question": f"Q {cid}", "answer": f"A {cid}"}


class FakeSearch:
    def __init__(self, hits):
        self.hits = hits

    def search(self, question, k=5):
        return self.hits[:k]


class FakeLLM:
    def __init__(self, reply):
        self.reply = reply
        self.calls = 0

    def invoke(self, messages):
        self.calls += 1
        return SimpleNamespace(content=self.reply)


def make_vari(hits, reply):
    vari = Vari.__new__(Vari)  # skip loading real models
    vari.search = FakeSearch(hits)
    vari.llm = FakeLLM(reply)
    return vari


def test_low_score_refuses_without_calling_llm():
    vari = make_vari([(chunk("a"), -9.0)], "should not be used")
    result = vari.ask("Can GST get me a bank loan?")
    assert result.refused
    assert result.text == NOT_FOUND
    assert vari.llm.calls == 0


def test_citations_map_to_chunk_ids():
    hits = [(chunk("a"), 3.0), (chunk("b"), 2.0), (chunk("c"), 1.0)]
    result = make_vari(hits, "Yes [2]. Also [3][9].").ask("q")
    assert result.cited == ["b", "c"]  # [9] does not exist and is ignored
    assert not result.refused


def test_model_refusal_is_detected():
    result = make_vari([(chunk("a"), 3.0)], NOT_FOUND).ask("q")
    assert result.refused


def test_newer_chunk_is_placed_before_outdated_one():
    old = chunk("old", "gst_traders_faq.pdf", "2017-06-30")
    new, other = chunk("new"), chunk("other")
    hits = [(other, 5.0), (old, 4.0), (new, 1.0)]
    result = prefer_newer(hits, {"old": "new"}, {"new": new})
    assert [c["id"] for c, _ in result] == ["other", "new", "old"]


def test_stem():
    assert stem("rates") == "rate"
    assert stem("class") == "class"