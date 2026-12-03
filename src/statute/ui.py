"""Statute — Streamlit interface (Day 11). Same pipeline, guardrails and logging as the CLI and web.py.

Run from the project folder (vLLM must be running):
  C:\\Users\\himal\\.venvs\\statute-win\\Scripts\\streamlit.exe run src/statute/ui.py
Settings (local only, no usage statistics) are in .streamlit/config.toml.
"""
import re
import threading

import httpx
import streamlit as st

from statute.checks import DISCLAIMER, LABEL
from statute.guard import FLAG_NOTE
from statute.logs import REASONS, log_feedback, log_request
from statute.pipeline import ask_statute
from statute.prompting import ABSTAIN, BACKEND, MODEL, OLLAMA, VLLM
from statute.retrieve import Retriever

EXAMPLES = [
    "Under the Budget Act (Northern Ireland) 2024, can resources authorised for current purposes be used for capital purposes?",
    "After the 2021 Welsh amendment to the local authority executive arrangements regulations, how must background papers be made available to the public?",
    "What is the capital of France?",
]
SOURCE_LINE = re.compile(r"^\[(\d+)\] (.*?) — (https://\S+)(.*)$")
STATUS = {"verified": ("Verified against live text", "green"),
          "text_differs": ("Live text differs — check the source", "orange")}

st.set_page_config(page_title="Statute — UK legislation answers", page_icon="⚖️", layout="centered")


# ---------- resources loaded once per server, shared by all sessions ----------
@st.cache_resource(show_spinner="Loading the legislation index (first start only, ~20 s)…")
def resources():
    client = httpx.Client(headers={"User-Agent": "statute-research-client/0.1"}, timeout=120, follow_redirects=True)
    return Retriever(), client, threading.Lock()   # lock: retriever's DB connection and GPU models are not thread-safe


@st.cache_data(ttl=15, show_spinner=False)
def model_server_up() -> bool:
    url = VLLM.replace("/chat/completions", "/models") if BACKEND == "vllm" else OLLAMA.replace("/api/chat", "/api/tags")
    try:
        return httpx.get(url, timeout=2).status_code == 200
    except httpx.HTTPError:
        return False


# ---------- turning a pipeline result into something easy to read ----------
def safe_md(text: str) -> str:
    """Model and legislation text is DATA: stop it from becoming links, HTML or headings when shown as Markdown."""
    return re.sub(r"([\\`*_{}\[\]()<>#|!])", r"\\\1", text)


def to_view(res: dict, rid: str) -> dict:
    answer = res["answer"]
    body_part, _, src_part = answer.partition("\nSources:\n")
    body = [l for l in body_part.splitlines() if l.strip() and l.strip() not in (DISCLAIMER, FLAG_NOTE)]
    used = sorted({int(n) for g in LABEL.findall(res.get("answer_p_labels", "")) for n in re.findall(r"P(\d+)", g)})
    sources = []
    for line in src_part.splitlines():
        m = SOURCE_LINE.match(line.strip())
        if not m:
            continue
        n = int(m.group(1))
        p = used[n - 1] if n <= len(used) else None
        check = res.get("source_checks", {}).get(p, {}) if p else {}
        sources.append({"n": n, "label": m.group(2), "url": m.group(3), "status": check.get("status"),
                        "prospective": "PROSPECTIVE" in m.group(4),
                        "text": res["passage_texts"][p - 1] if p and p <= len(res.get("passage_texts", [])) else ""})
    return {"request_id": rid, "abstained": answer.startswith(ABSTAIN) or not sources, "body": body,
            "sources": sources, "flagged": FLAG_NOTE in answer, "timings": res.get("timings", {})}


def show_answer(v: dict) -> None:
    if v["flagged"]:
        st.warning("Your question or a retrieved passage contained instructions. They were removed and ignored.",
                   icon="🛡️")
    if v["abstained"]:
        st.info("**No provision found.** Nothing in the indexed legislation clearly answers this, so Statute "
                "won't guess. Try naming the Act or Regulations and the year, or ask one thing at a time.", icon="🔎")
    else:
        st.badge(f"Answered from {len(v['sources'])} provision{'s' if len(v['sources']) != 1 else ''}",
                 icon=":material/gavel:", color="blue")
        for para in v["body"]:
            st.markdown(safe_md(para).replace(r"\[", "[").replace(r"\]", "]"))   # keep [1] citation markers readable
        st.markdown("**Sources**")
        for s in v["sources"]:
            with st.container(border=True):
                st.markdown(f"**[{s['n']}]** {safe_md(s['label'])}")
                label, colour = STATUS.get(s["status"], ("Not checked", "gray"))
                cols = st.columns([3, 2])
                with cols[0]:
                    st.badge(label, color=colour)
                    if s["prospective"]:
                        st.badge("Prospective — may not be in force yet", color="orange")
                with cols[1]:
                    st.link_button("Open on legislation.gov.uk", s["url"], width="stretch")
                if s["text"]:
                    with st.expander("Show the provision text Statute read"):
                        st.text(s["text"])
    t = v["timings"]
    if t:
        st.caption(f"{t.get('total_s', 0):.1f} s · search {t.get('retrieve_s', 0):.1f} s · "
                   f"answer {t.get('answer_s', 0):.1f} s · source check {t.get('verify_s', 0):.1f} s · "
                   f"ref {v['request_id']}")
    st.caption(DISCLAIMER)


def feedback_widget(rid: str) -> None:
    def save():
        val = st.session_state.get(f"fb_{rid}")
        if val is not None:
            log_feedback(rid, "up" if val == 1 else "down", source="streamlit")
            st.toast("Thanks — your feedback was saved.", icon="✅")

    def save_details():
        log_feedback(rid, "down", comment=st.session_state.get(f"why_text_{rid}", ""), source="streamlit",
                     reasons=st.session_state.get(f"why_{rid}") or [])
        st.session_state[f"why_done_{rid}"] = True
        st.toast("Thanks — that helps us fix it.", icon="✅")

    st.feedback("thumbs", key=f"fb_{rid}", on_change=save)
    if st.session_state.get(f"fb_{rid}") == 0 and not st.session_state.get(f"why_done_{rid}"):
        with st.container(border=True):                        # only after a thumbs-down, and only until sent
            st.markdown("**What went wrong?** (optional)")
            st.pills("Reasons", REASONS, selection_mode="multi", key=f"why_{rid}", label_visibility="collapsed")
            st.text_input("Anything else?", key=f"why_text_{rid}", max_chars=500,
                          placeholder="e.g. it cited the 2023 Act, I asked about 2024")
            st.button("Send", key=f"why_send_{rid}", on_click=save_details)


# ---------- sidebar: status, how it works, tips ----------
with st.sidebar:
    st.header("⚖️ Statute")
    up = model_server_up()
    st.markdown(f"**Model server:** {'🟢 online' if up else '🔴 offline'}  \n`{BACKEND}` · `{MODEL}`")
    if not up:
        st.caption("Start it in a terminal:  \n`wsl env GPU_UTIL=0.6 bash /mnt/c/Users/himal/OneDrive/Desktop/"
                   "Project/scripts/serve_vllm.sh`")
    st.subheader("How answers are made")
    st.markdown("1. Search 124,796 passages of UK legislation\n"
                "2. Keep the 8 most relevant in-force provisions\n"
                "3. Write an answer that cites each claim\n"
                "4. Check every cited source against legislation.gov.uk")
    st.subheader("Tips")
    st.markdown("- Name the **Act or Regulations and year**\n- Ask **one question** at a time\n"
                "- Open the source link before relying on an answer")
    if st.button("New conversation", width="stretch", disabled=not st.session_state.get("messages")):
        st.session_state.messages = []
        st.session_state.pop("examples", None)          # else the last example would be asked again
        st.rerun()
    st.caption("Runs on this computer only. Questions are logged locally for quality checks.")

# ---------- main area ----------
st.title("Ask about UK legislation")
st.caption("Answers come only from legislation.gov.uk, with every claim cited. "
           "General information only, not legal advice.")

if "messages" not in st.session_state:
    st.session_state.messages = []
retriever, client, lock = resources()

for m in st.session_state.messages:
    with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "⚖️"):
        if m["role"] == "user":
            st.text(m["content"])
        else:
            show_answer(m["view"])
            feedback_widget(m["view"]["request_id"])

picked = None
if not st.session_state.messages:
    st.markdown("**Try an example:**")
    picked = st.pills("Examples", EXAMPLES, key="examples", label_visibility="collapsed")

question = st.chat_input("Ask a question about UK legislation…", max_chars=1000, disabled=not up) or picked
if question:
    question = question.strip()
    if len(question) < 3:
        st.toast("Please type a longer question.", icon="✏️")
    else:
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user", avatar="🧑"):
            st.text(question)
        with st.chat_message("assistant", avatar="⚖️"):
            with st.status("Searching legislation and checking sources…", expanded=False) as status:
                try:
                    with lock:
                        res = ask_statute(question, retriever, client)
                    rid = log_request(res, source="streamlit")
                    view = to_view(res, rid)
                    status.update(label="Done", state="complete")
                except (httpx.HTTPError, KeyError) as e:
                    status.update(label="The model server did not answer", state="error")
                    st.error(f"Could not get an answer ({type(e).__name__}). Check that the model server is running.")
                    st.stop()
            show_answer(view)
            feedback_widget(rid)
        st.session_state.messages.append({"role": "assistant", "view": view})
