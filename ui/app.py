import os
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

st.set_page_config(page_title="Engineering Knowledge Copilot", page_icon="🔎")
st.title("Engineering Knowledge Copilot")
st.caption("Answers about FastAPI from the official docs and answered GitHub Discussions, with sources.")

EXAMPLES = ["How do I run background tasks in FastAPI?",
            "How do I enable CORS in my FastAPI app?",
            "How does dependency injection with yield work?"]
cols = st.columns(len(EXAMPLES))
for col, example in zip(cols, EXAMPLES):
    if col.button(example, use_container_width=True):
        st.session_state["q"] = example

question = st.text_input("Ask a question", key="q")

if st.button("Ask", type="primary") and question.strip():
    with st.spinner("Searching the docs and discussions..."):
        try:
            r = requests.post(f"{API_URL}/ask", json={"question": question}, timeout=120)
        except requests.RequestException:
            st.error("Cannot reach the API. Is the backend running?")
            st.stop()
    if r.status_code == 200:
        data = r.json()
        if data["refused"]:
            st.warning("I couldn't find this in the available sources. Closest sources are listed below.")
        else:
            st.markdown(data["answer"])
        st.subheader("Sources")
        for s in data["sources"]:
            kind = "Docs" if s["source_type"] == "docs" else "Discussion"
            st.markdown(f"{s['n']}. [{s['title']}]({s['url']}) ({kind}, similarity {s['score']})")
        st.caption(f"{data['latency_s']}s, {data['prompt_tokens']} tokens in, "
                   f"{data['completion_tokens']} out, about ${data['cost_usd']:.6f}")
    elif r.status_code == 429:
        st.error("Too many requests. Please wait a minute.")
    elif r.status_code == 422:
        st.error("Please enter a question of at least 3 characters.")
    else:
        st.error(r.json().get("detail", "Something went wrong."))
