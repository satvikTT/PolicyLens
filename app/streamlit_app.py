"""Optional Streamlit client. The Windows launcher uses the richer web client."""

import html
import json
import re
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.corpus import BASE
from src.search import METHODS
from src.service import Workspace

st.set_page_config(page_title="PolicyLens", layout="wide", page_icon="🔍")


@st.cache_resource
def get_workspace():
    return Workspace(demo=True, directory=BASE / ".streamlit_runtime")


ws = get_workspace()
st.title("PolicyLens")
st.caption("Local retrieval · PDF page citations · Synthetic clearance examples")
with st.sidebar:
    role = st.selectbox("Simulated role", ["public", "internal", "restricted"])
    method = st.selectbox("Method", METHODS, index=1)
    meta = ws.metadata(role)
    docs = meta["documents"]
    source = st.selectbox(
        "Source",
        [None, *docs],
        format_func=lambda x: docs[x]["label"] if x else "All sources",
    )
    k = st.slider("Results", 1, 10, 5)
    st.caption(
        "Audit integrity · " + ("intact" if meta["audit"]["valid"] else "failed")
    )
search, metrics = st.tabs(["Search", "Benchmarks"])
with search:
    question = st.text_input(
        "Search policy documents",
        "How much time does CERT-In allow to report cyber incidents?",
        max_chars=450,
    )
    if question.strip():
        response = ws.search(role, question, method, k, source)
        st.caption(f"{len(response['hits'])} pages · {response['elapsed']} ms")
        if not response["hits"]:
            st.info(
                "Blocked by the instruction filter."
                if response["blocked"]
                else "No matching evidence."
            )
        for i, hit in enumerate(response["hits"], 1):
            info = docs[hit["doc"]]
            with st.container(border=True):
                st.subheader(f"{i}. {info['label']} · PDF p. {hit['page']}")
                words = re.split(r"(\b\w+\b)", hit["text"])
                marked = "".join(
                    f"<mark>{html.escape(w)}</mark>"
                    if w.lower() in response["terms"]
                    else html.escape(w)
                    for w in words
                )
                st.html(f"<p>{marked}</p>")
                st.caption(f"Score {hit['score']:.4f} · {info['year']}")
                if "source" in info:
                    st.link_button(
                        "Publisher PDF", info["source"] + f"#page={hit['page']}"
                    )
with metrics:
    data = json.loads(
        (BASE / "experiments" / "summary.json").read_text(encoding="utf8")
    )
    st.subheader("Public corpus · unique page ranks")
    st.dataframe(data["results"], hide_index=True)
    st.caption(
        "rr is MRR@10. The rejection count applies only to unsupported questions. Scores use AI-assisted labels."
    )
