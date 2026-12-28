import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import streamlit as st

from vari.answer import DISCLAIMER, SOURCE_NAMES, Vari
from vari.freshness import field

EXAMPLES = [
    "I sell goods but also do small repair work. Can I still use the composition scheme?",
    "Do small shops in the composition scheme file GST returns every month?",
    "In the composition scheme, can I claim back the GST my suppliers charge me?",
    "Can GST help me get a bank loan for my shop?",
]

st.set_page_config(page_title="Vari · GST helper", page_icon="🧾", layout="centered")

st.markdown(
    """
    <style>
    #MainMenu, footer, [data-testid="stToolbar"] {visibility: hidden;}
    .block-container {padding-top: 2rem; max-width: 820px;}
    .vari-title {font-size: 2.4rem; font-weight: 700; color: #1F2A55; margin-bottom: 0;}
    .vari-sub {color: #4B5563; margin-top: 0.2rem;}
    .vari-rule {height: 2px; width: 64px; background: #B08D57; border: 0; margin: 0.6rem 0 0.4rem;}
    .pill {display: inline-block; padding: 0.2rem 0.7rem; margin: 0.3rem 0.3rem 0 0;
           border-radius: 999px; background: #F3EBDD; color: #1F2A55;
           border: 1px solid #E4D6BC; font-size: 0.85rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource(show_spinner="Loading search models...")
def load_vari():
    return Vari()


def sources_of(vari, result):
    out = []
    for n, cid in enumerate(result.retrieved, start=1):
        if cid in result.cited:
            c = vari.search.by_id[cid]
            out.append({
                "n": n,
                "name": SOURCE_NAMES.get(field(c, "source"), field(c, "source")),
                "question": field(c, "question"),
                "answer": field(c, "answer")[:300],
            })
    return out


def show_sources(sources):
    if not sources:
        return
    with st.expander(f"Sources ({len(sources)})"):
        for s in sources:
            with st.container(border=True):
                st.markdown(f"**[{s['n']}] {s['name']}**")
                st.markdown(f"*{s['question']}*")
                st.caption(s["answer"] + "…")


def show_answer(turn, show_details):
    if turn.get("refused"):
        st.info(turn["content"])
    else:
        st.markdown(turn["content"])
        st.caption(DISCLAIMER)
    show_sources(turn.get("sources"))
    if show_details and turn.get("details"):
        st.caption(turn["details"])


with st.sidebar:
    st.markdown("### How Vari works")
    st.markdown(
        "1. Hybrid search: meaning + keywords\n"
        "2. A reranker picks the best 5\n"
        "3. Newer rules ranked above old ones\n"
        "4. Gemini answers only from those sources\n"
        "5. Says *I couldn't find this* when unsure"
    )
    c1, c2 = st.columns(2)
    c1.metric("Retrieval hit@5", "76%")
    c2.metric("Test questions", "51")
    show_details = st.toggle("Show retrieval details")
    if st.button("Clear chat", use_container_width=True):
        st.session_state.history = []
        st.rerun()

st.markdown('<p class="vari-title">Vari</p>', unsafe_allow_html=True)
st.markdown('<hr class="vari-rule">', unsafe_allow_html=True)
st.markdown('<p class="vari-sub">GST answers for small shop owners, from official FAQs.</p>',
            unsafe_allow_html=True)
st.markdown(
    '<span class="pill">Official GST FAQs</span>'
    '<span class="pill">Cites every fact</span>'
    '<span class="pill">Says "I don\'t know"</span>',
    unsafe_allow_html=True,
)

vari = load_vari()
st.session_state.setdefault("history", [])

typed = st.chat_input("Ask a GST question...")
question = typed or st.session_state.pop("pending", None)

if not st.session_state.history and not question:
    st.write("")
    st.markdown("**Try a question:**")
    cols = st.columns(2)
    for i, ex in enumerate(EXAMPLES):
        if cols[i % 2].button(ex, key=f"ex{i}", use_container_width=True):
            st.session_state.pending = ex
            st.rerun()

for turn in st.session_state.history:
    avatar = "🧾" if turn["role"] == "assistant" else "🙂"
    with st.chat_message(turn["role"], avatar=avatar):
        if turn["role"] == "user":
            st.markdown(turn["content"])
        else:
            show_answer(turn, show_details)

if question:
    st.session_state.history.append({"role": "user", "content": question})
    with st.chat_message("user", avatar="🙂"):
        st.markdown(question)
    with st.chat_message("assistant", avatar="🧾"):
        with st.spinner("Searching the GST FAQs..."):
            result = vari.ask(question)
        turn = {
            "role": "assistant",
            "content": result.text,
            "refused": result.refused,
            "sources": sources_of(vari, result),
            "details": f"top score {result.top_score:.2f} · refused: {result.refused} · "
                       f"retrieved: {', '.join(result.retrieved)}",
        }
        show_answer(turn, show_details)
    st.session_state.history.append(turn)