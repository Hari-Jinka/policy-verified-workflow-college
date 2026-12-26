import pandas as pd
import streamlit as st
import yaml

import uikit as ui

ui.topbar("Policy Manager", "Publish new rule versions. They apply to the very next request.", ui.user()["name"])
services = ui.get("/services")
names = {s["id"]: s["name"] for s in services}
pick = st.selectbox("Service", list(names), format_func=lambda s: names[s])
hist = ui.get(f"/admin/policies/{pick}")
active = next((h for h in hist if h["status"] == "active"), None) if isinstance(hist, list) else None

left, right = st.columns([1.5, 1])
with left:
    st.markdown("#### Edit rules")
    start = yaml.safe_dump(active["rules"], sort_keys=False, allow_unicode=True) if active else (
        "- id: NEW-01\n  type: required_approvals\n  approvers: [hod]\n  message: approval from hod is required\n")
    text = st.text_area("Rules (YAML)", value=start, height=380, key=f"yaml_{pick}_{active['version'] if active else 0}")
    note = st.text_input("What changed? (shown to students under What's new)", max_chars=500, key=f"note_{pick}")
    if st.button("Validate and publish as a new version", type="primary"):
        try:
            rules = yaml.safe_load(text)
        except yaml.YAMLError as e:
            st.error(f"That is not valid YAML: {e}")
            rules = None
        if rules is not None:
            out = ui.post("/admin/policies", {"service": pick, "rules": rules, "note": note})
            if ui.is_error(out):
                st.error(out["error"]["message"])
            else:
                st.success(f"Published version {out['version']}. It is live now.")
                st.rerun()
with right:
    st.markdown("#### Versions")
    if isinstance(hist, list) and hist:
        for h in hist:
            with st.container(border=True):
                st.markdown(f"**v{h['version']}** {'🟢 active' if h['status'] == 'active' else ''}  \n"
                            f"{h['created_at'][:16].replace('T', ' ')} · {ui.esc(h['created_by'] or '')}  \n{ui.esc(h['note'] or '')}",
                            unsafe_allow_html=True)
                if h["status"] != "active" and st.button(f"Make v{h['version']} active", key=f"act_{h['id']}"):
                    out = ui.post(f"/admin/policies/{h['id']}/activate")
                    st.error(out["error"]["message"]) if ui.is_error(out) else st.rerun()
    else:
        st.info("No rules yet for this service. Write the first set on the left.")
    with st.expander("Rule types and allowed names"):
        cat = ui.get("/catalogue")
        st.markdown("""
- `action_before`: needs `action` and `before` (the first must happen earlier than the second)
- `required_approvals`: needs `approvers` (list of roles that must approve)
- `approval_order`: needs `first` and `then`
- `required_inputs`: needs `action` and `inputs` (list of files/forms)
- `action_actor`: needs `action` and `actor` (only that role may do it)

Every rule also needs a unique `id` and a plain-language `message`.""")
        st.markdown("**Actions:** " + ", ".join(f"`{a}`" for a in cat["actions"]))
        st.markdown("**Roles:** " + ", ".join(f"`{a}`" for a in cat["actors"]))
