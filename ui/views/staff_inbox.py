import streamlit as st

import uikit as ui

me = ui.user()
ui.topbar("My Tasks", f"Steps waiting for you as {ui.ROLE_LABEL.get(me['role'], me['role'])}", me["name"])
items = ui.get("/inbox")
if ui.is_error(items):
    st.error(items["error"]["message"])
    st.stop()
if not items:
    st.success("Nothing is waiting for you right now.")
for t in items:
    title, _ = ui.step_title(t)
    with st.container(border=True):
        st.markdown(f"**{ui.esc(title)}** · request `{t['request_id']}` · {ui.esc(t['requester'] or '-')} · {ui.esc(t['service'] or '-')}",
                    unsafe_allow_html=True)
        st.caption("Requested " + t["requested_at"][:16].replace("T", " "))
        st.write(t["request_text"])
        if t["documents"]:
            st.markdown("**Documents**")
            for d in t["documents"]:
                data = ui.get_bytes(f"/documents/{d['id']}/download")
                if data is not None:
                    st.download_button(f"{d['label']}: {d['filename']}", data, file_name=d["filename"], key=f"dl_{d['id']}")
        note = st.text_input("Note (required when rejecting)", key=f"note_{t['id']}", max_chars=500)
        c1, c2, _ = st.columns([1, 1, 4])
        if c1.button("Approve", type="primary", key=f"ap_{t['id']}"):
            out = ui.post(f"/tasks/{t['id']}/decide", {"decision": "approve", "note": note})
            st.error(out["error"]["message"]) if ui.is_error(out) else st.rerun()
        if c2.button("Reject", key=f"rj_{t['id']}"):
            out = ui.post(f"/tasks/{t['id']}/decide", {"decision": "reject", "note": note})
            st.error(out["error"]["message"]) if ui.is_error(out) else st.rerun()
