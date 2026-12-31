import os
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
ISSUE_URL = "https://github.com/pandas-dev/pandas/issues/"


def post(path, payload):
    """Call the API. Stop the page with a clear message on any error."""
    try:
        r = requests.post(f"{API_URL}{path}", json=payload, timeout=180)
    except requests.RequestException:
        st.error("Cannot reach the API. Is the backend running?")
        st.stop()
    if r.status_code != 200:
        detail = r.json().get("detail", "Something went wrong.")
        st.error(detail if isinstance(detail, str) else "Please check the length of your input.")
        st.stop()
    return r.json()


st.set_page_config(page_title="Engineering Knowledge Copilot", page_icon="🔎")
st.title("Engineering Knowledge Copilot")
ask_tab, triage_tab = st.tabs(["Ask", "Issue triage"])

with ask_tab:
    st.caption("Answers about FastAPI from the official docs and answered GitHub Discussions.")
    question = st.text_input("Ask a question")
    use_grader = st.checkbox("Grade search results and rewrite the query")
    use_checker = st.checkbox("Check the answer against the sources")

    if st.button("Ask", type="primary") and question.strip():
        with st.spinner("Running the graph..."):
            data = post("/ask", {"question": question, "use_grader": use_grader,
                                 "use_checker": use_checker})
        if data["refused"]:
            st.warning(data["answer"])
        else:
            st.markdown(data["answer"])
        with st.expander(f"Steps taken (route: {data['route']})", expanded=True):
            for i, s in enumerate(data["steps"], start=1):
                tokens = s.get("prompt_tokens", 0) + s.get("completion_tokens", 0)
                extra = s.get("reason") or (s.get("query") if s["node"] != "retrieve" else "")
                st.text(f"{i}. {s['node']}  {s['seconds']}s  {tokens or ''}  {extra or ''}")
        if data["sources"]:
            st.subheader("Sources")
            for s in data["sources"]:
                st.markdown(f"{s['n']}. [{s['title']}]({s['url']}) (similarity {s['score']})")
        st.caption(f"{data['latency_s']}s, {data['prompt_tokens']} tokens in, "
                   f"{data['completion_tokens']} out, about ${data['cost_usd']:.6f}")

with triage_tab:
    st.caption("Checks a new pandas issue. Posting is simulated and needs your approval.")
    title = st.text_input("Issue title")
    body = st.text_area("Issue description")
    if st.button("Triage") and title.strip():
        with st.spinner("Searching older issues..."):
            st.session_state["triage"] = post("/triage", {"title": title, "body": body})
    result = st.session_state.get("triage")
    if result:
        st.subheader("Proposed comment")
        st.code(result["comment"], language=None)
        for item in result["related"]:
            st.markdown(f"[#{item['number']}]({ISSUE_URL}{item['number']}) similarity {item['score']}")
            st.text(item["title"])
        approve, reject = st.columns(2)
        choice = None
        if approve.button("Approve"):
            choice = True
        if reject.button("Reject"):
            choice = False
        if choice is not None:
            done = post(f"/triage/{result['run_id']}/decision", {"approve": choice})
            del st.session_state["triage"]
            st.success(done["status"])