import time

import httpx
import streamlit as st

import uikit as ui


def use_example(text):
    st.session_state.text = text


def render(show_banner):
    cfg = ui.config()
    name = (st.session_state.get("student_name") or "Student").strip() or "Student"
    ui.topbar("Policy-Verified AI Workflow Generation", f"for College Administrative Services · {cfg['app_name']}", name)
    if show_banner:
        st.markdown(f'<div class="pv-banner"><div style="font-size:2.6rem">🎓</div><div><h2>Welcome, {ui.esc(name)}!</h2>'
                    f'<p>Create your request in simple language. We\'ll handle the rest.</p></div></div>',
                    unsafe_allow_html=True)

    st.session_state.setdefault("text", "")
    left, right = st.columns([2.2, 1.2])
    with left:
        st.markdown("#### New Request")
        st.text_area("Your request", key="text", height=110, max_chars=1000, label_visibility="collapsed",
                     placeholder="Describe what you need, in your own words…")
        go = st.button("Submit Request  →", type="primary")
    with right:
        st.markdown("**Popular services:**")
        try:
            services = ui.get("/services")
        except Exception:
            services = []
        with st.container(key="chips"):
            for s in services:
                st.button(s["name"], key=f"chip_{s['id']}", on_click=use_example,
                          args=(ui.EXAMPLES.get(s["id"], s["description"]),))

    if go:
        st.session_state.pop("last_rid", None)  # never keep showing an older result after a new submit
        text = st.session_state.text.strip()
        if len(text) < 10:
            st.warning("Please write at least 10 characters.")
        else:
            try:
                sub = ui.post("/requests", {"text": text, "requester": name})
                if ui.is_error(sub):
                    st.error(sub["error"]["message"])
                else:
                    rid, result = sub["request_id"], None
                    with st.status("Checking your request against college rules...", expanded=False) as box:
                        for _ in range(60):
                            result = ui.get(f"/requests/{rid}")
                            if result.get("status") in ui.TERMINAL:
                                break
                            time.sleep(1)
                        box.update(label="Done", state="complete")
                    st.session_state.last_rid = rid
            except httpx.HTTPError:
                st.error("Cannot reach the server. Check that the API is running "
                         "(uvicorn src.api.main:app --reload).")
                return
    if st.session_state.get("last_rid"):
        ui.show_result(st.session_state.last_rid)
