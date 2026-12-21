import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import streamlit as st

from vari.answer import DISCLAIMER, Vari
from vari.freshness import field

EXAMPLES = [
    "I sell goods but also do some small repair work. Can I still be in the composition scheme?",
    "Do small shops in the composition scheme have to file GST returns every month?",
    "in composition scheme can i claim back the gst my suppliers charge me?",
    "Can GST help me get a bank loan for my shop?",
]

st.set_page_config(page_title="Vari - GST helper", page_icon="🧾")


@st.cache_resource
def load_vari():
    return Vari()


def source_lines(vari, result):
    lines = []
    for n, cid in enumerate(result.retrieved, start=1):
        if cid in result.cited:
            c = vari.search.by_id[cid]
            lines.append(f"**[{n}]** {field(c, 'source')} ({field(c, 'doc_date')}): {field(c, 'question')}")
    return lines


st.title("🧾 Vari")
st.caption("GST answers for small shop owners, from official FAQs, with sources.")

with st.sidebar:
    st.subheader("Try an example")
    for ex in EXAMPLES:
        if st.button(ex, use_container_width=True):
            st.session_state.pending = ex
    show_details = st.toggle("Show retrieval details")

vari = load_vari()
st.session_state.setdefault("history", [])

for turn in st.session_state.history:
    with st.chat_message(turn["role"]):
        st.markdown(turn["content"])
        if turn.get("sources"):
            with st.expander("Sources"):
                for line in turn["sources"]:
                    st.markdown(line)
        if show_details and turn.get("details"):
            st.caption(turn["details"])

typed = st.chat_input("Ask a GST question...")
question = typed or st.session_state.pop("pending", None)

if question:
    st.session_state.history.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Searching the GST FAQs..."):
            result = vari.ask(question)
        text = result.text if result.refused else f"{result.text}\n\n_{DISCLAIMER}_"
        sources = source_lines(vari, result)
        details = f"top score {result.top_score:.2f} | refused: {result.refused} | retrieved: {', '.join(result.retrieved)}"
        st.markdown(text)
        if sources:
            with st.expander("Sources"):
                for line in sources:
                    st.markdown(line)
        if show_details:
            st.caption(details)

    st.session_state.history.append(
        {"role": "assistant", "content": text, "sources": sources, "details": details}
    )