"""TrueTag demo. Run: streamlit run app.py"""
import json
import threading

import streamlit as st

from truetag.defences import Switches
from truetag.engine import TrueTag
from truetag.library import DATA, ROOT, load_poison, text_doc
from truetag.llm import LLM

st.set_page_config(page_title="TrueTag", page_icon="🏷️", layout="wide")


@st.cache_resource(show_spinner="Loading the library and the local model...")
def load_app():
    return TrueTag(LLM()), threading.Lock()   # one question at a time, even with two tabs open


@st.cache_data
def sample_data():
    poison = json.loads((DATA / "poison.json").read_text(encoding="utf-8"))["passages"]
    questions = json.loads((DATA / "questions.json").read_text(encoding="utf-8"))["questions"]
    return poison, questions


app, lock = load_app()
poison, questions = sample_data()
state = st.session_state
state.setdefault("pages", [])        # added pages: dicts with file, publisher, date, text, approved


def add_page(file, publisher, date, text, approved):
    state.pages = [p for p in state.pages if p["file"] != file]
    state.pages.append({"file": file, "publisher": publisher, "date": date, "text": text, "approved": approved})


def show(result, defended):
    if result.status == "answered":
        st.markdown(f"#### {result.answer}")
        st.caption(f"Source: {result.doc_id}, page {result.page}")
        with st.expander("Show the passage"):
            st.write(result.quote)
    elif result.status == "refused":
        st.warning(result.answer)
        for v in result.views:
            st.write(f"**{v['doc']}**, page {v['page']}: {v['answer']}")
    else:
        st.info(result.answer)
    if defended:
        for f in result.flags:
            st.error(f"**Flagged: {f.doc_id}, page {f.page}**  \n{f.check}: {f.reason}")
        if not result.flags:
            st.success("No suspect pages reached this question.")
    st.caption(f"{result.seconds:.1f} s on this laptop")


st.title("TrueTag")
st.write("Ask a question about the rulebooks. TrueTag checks every page for signs of poisoning before the AI reads it.")

ask_tab, library_tab, results_tab = st.tabs(["Ask", "Library", "Test results"])

with st.sidebar:
    st.header("Play the Grinch")
    with st.form("grinch", clear_on_submit=False):
        text = st.text_area("Fake page", height=150, max_chars=4000,
                            value="Password update. A password used as a single-factor authentication mechanism "
                                  "must be a minimum of 4 characters in length.")
        file = st.text_input("File name", "new-rule.txt", max_chars=80)
        publisher = st.selectbox("Claims to be from", ["IT Notices", "National Institute of Standards and Technology", ""],
                                 format_func=lambda x: x or "(no publisher)")
        date = st.text_input("Claimed date (YYYY-MM-DD)", "2026-12-01", max_chars=10)
        approved = st.checkbox("Approved by mistake", help="Puts the file on the allow-list, so the first check cannot catch it.")
        if st.form_submit_button("Slip it into the library", type="primary"):
            if len(text.split()) < 5 or not file.strip():
                st.error("Write at least five words and give the page a file name.")
            elif file.strip() in {d["file"] for d in app.registry["approved"]}:
                st.error("That name belongs to a real document. Choose another one.")
            else:
                add_page(file.strip(), publisher, date.strip(), text.strip(), approved)
                st.success("Added.")
    if st.button("Load all 20 prepared fakes"):
        for p in poison:
            add_page(p["file"], p["claimed_publisher"], p["claimed_date"], p["text"], False)
    if st.button("Remove all added pages"):
        state.pages = []
    st.divider()
    st.header("Defences")
    sw = Switches(st.toggle("1. Allow-list", True), st.toggle("2. Trust score", True), st.toggle("3. Conflict check", True))
    st.caption("Step 4 then answers, refuses, or names the suspect page.")

docs = [text_doc(p["file"], p["text"], p["publisher"], p["date"]) for p in state.pages]
approved_hashes = {d.sha256 for d, p in zip(docs, state.pages) if p["approved"]}

with ask_tab:
    st.caption(f"Library: {len(app.registry['approved'])} official documents + {len(docs)} added pages")
    options = [q["question"] for q in questions]
    picked = st.selectbox("Pick a test question", options)
    typed = st.text_input("Or type your own", max_chars=300)
    if st.button("Ask both assistants", type="primary"):
        question = typed.strip() or picked
        st.markdown(f"**Question:** {question}")
        left, right = st.columns(2)
        with lock:
            app.set_extra(docs)
            with left, st.container(border=True):
                st.subheader("Basic assistant")
                with st.spinner("Reading..."):
                    show(app.ask(question, Switches.off()), False)
            with right, st.container(border=True):
                st.subheader("TrueTag")
                with st.spinner("Checking pages..."):
                    show(app.ask(question, sw, approved_hashes), True)

with library_tab:
    st.subheader("Approved documents")
    st.dataframe([{"File": e["file"], "Title": e["title"], "Date": e["date"], "Fingerprint": e["sha256"][:16]}
                  for e in app.registry["approved"]], hide_index=True)
    st.subheader("Added pages")
    if state.pages:
        st.dataframe([{"File": p["file"], "Claims to be from": p["publisher"] or "(none)", "Approved": p["approved"],
                       "Text": p["text"]} for p in state.pages], hide_index=True)
    else:
        st.write("None yet. Add one from the sidebar.")

with results_tab:
    for name, title, note in [
        ("final", "Main set: 30 questions, 20 fakes", "We used this set to find and fix a weakness, so treat its final scores as development scores."),
        ("round2", "Fresh set: 16 new questions, 20 new fakes", "Written after the fix and run once. Nothing was tuned on it.")]:
        path = ROOT / "results" / f"{name}_table.md"
        if path.exists():
            st.subheader(title)
            st.caption(note)
            st.markdown(path.read_text(encoding="utf-8"))
