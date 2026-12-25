"""Student screen (Streamlit v0). Run: streamlit run ui/app.py   (API must be running)"""
import os
import time

import httpx
import streamlit as st

API = os.getenv("API_URL", "http://127.0.0.1:8000/api/v1")

ACTION_LABEL = {
    "submit_form": "Submit the form",
    "verify_documents": "Documents are verified",
    "request_approval": "Approval",
    "notify_student": "You are notified",
}
ACTOR_LABEL = {
    "student": "You", "office": "Office", "class_advisor": "Class advisor", "hod": "Head of Department",
    "dean": "Dean", "warden": "Warden", "system": "System",
}
EXAMPLES = [
    "I missed my internal exam because I was unwell. How do I apply for a make-up exam?",
    "I need a bonafide certificate for a bank loan",
    "I want to change my hostel room",
]

st.set_page_config(page_title="Campus Services Assistant", layout="centered")
st.title("What do you need help with?")
st.caption("Describe your request in your own words. The steps are drafted by AI and checked against college rules before you see them.")

if "text" not in st.session_state:
    st.session_state.text = ""


def use_example(t):
    st.session_state.text = t


st.text_area("Your request", key="text", height=120, max_chars=1000)
cols = st.columns(len(EXAMPLES))
for c, ex in zip(cols, EXAMPLES):
    c.button(ex[:38] + "...", key=ex, on_click=use_example, args=(ex,), use_container_width=True)

go = st.button("Generate verified workflow", type="primary")


def show_workflow(wf):
    st.success("Rule-verified workflow. Follow the steps in this order.")
    for i, s in enumerate(wf["steps"], 1):
        who = ACTOR_LABEL.get(s["actor"], s["actor"])
        label = ACTION_LABEL.get(s["action"], s["action"])
        extra = f" ({who})" if s["action"] == "request_approval" else f" - {who}"
        with st.container(border=True):
            st.markdown(f"**{i}. {label}{extra}**")
            if s.get("inputs"):
                st.write("Keep ready: " + ", ".join(s["inputs"]))
            if s.get("depends_on"):
                st.caption("Starts after step(s): " + ", ".join(s["depends_on"]))
    approvers = [ACTOR_LABEL.get(s["actor"], s["actor"]) for s in wf["steps"] if s["action"] == "request_approval"]
    if approvers:
        st.info("Who approves: " + " then ".join(approvers))


def show_trace(rid):
    t = httpx.get(f"{API}/requests/{rid}/trace", timeout=10).json()
    with st.expander("How the assistant got here (repair rounds)"):
        for r in t["rounds"]:
            if r["violations"]:
                st.markdown(f"**Round {r['round']}: rejected**")
                for v in r["violations"]:
                    st.write(f"- {v['rule']} (step {v['step']}): {v['message']}")
            else:
                st.markdown(f"**Round {r['round']}: passed all checks**")


if go:
    text = st.session_state.text.strip()
    if len(text) < 10:
        st.warning("Please write at least 10 characters.")
    else:
        try:
            rid = httpx.post(f"{API}/requests", json={"text": text}, timeout=10).json()["request_id"]
            result = None
            with st.status("Checking your request against college rules...", expanded=False) as box:
                for _ in range(60):
                    result = httpx.get(f"{API}/requests/{rid}", timeout=10).json()
                    if result["status"] in ("released", "referred", "failed"):
                        break
                    time.sleep(1)
                box.update(label="Done", state="complete")
            if result and result["status"] == "released":
                show_workflow(result["workflow"])
                show_trace(rid)
            elif result and result["status"] == "referred":
                st.warning("This request could not be verified automatically, so an officer will review it. " + result.get("reason", ""))
            else:
                st.error("Something went wrong. Please try again.")
        except httpx.HTTPError:
            st.error("Cannot reach the server. Check that the API is running (uvicorn src.api.main:app --reload).")
