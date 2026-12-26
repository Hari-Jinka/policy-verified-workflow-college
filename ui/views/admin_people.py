import pandas as pd
import streamlit as st

import uikit as ui

ui.topbar("Notices & Users", "Announce things to students and manage accounts", ui.user()["name"])
t_notice, t_users = st.tabs(["Post a notice", "Accounts"])

with t_notice:
    with st.form("notice", clear_on_submit=True):
        title = st.text_input("Title", max_chars=200)
        body = st.text_area("Details", max_chars=2000)
        if st.form_submit_button("Publish notice", type="primary"):
            out = ui.post("/admin/announcements", {"title": title, "body": body})
            st.error(out["error"]["message"]) if ui.is_error(out) else st.success("Published under Policies & Updates → What's new.")

with t_users:
    rows = ui.get("/admin/users")
    if ui.is_error(rows):
        st.error(rows["error"]["message"])
        st.stop()
    st.dataframe(pd.DataFrame([{"ID": r["id"], "Username": r["username"], "Name": r["name"],
                                "Role": ui.ROLE_LABEL.get(r["role"], r["role"]), "Active": bool(r["active"])} for r in rows]),
                 hide_index=True, width="stretch")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### Add a staff or faculty account")
        with st.form("newuser", clear_on_submit=True):
            username = st.text_input("Username")
            name = st.text_input("Full name")
            role = st.selectbox("Role", [r for r in ui.ROLE_LABEL if r != "student"], format_func=lambda r: ui.ROLE_LABEL[r])
            pw = st.text_input("Temporary password (at least 8 characters)", type="password")
            if st.form_submit_button("Create account"):
                out = ui.post("/admin/users", {"username": username, "name": name, "role": role, "password": pw})
                if ui.is_error(out):
                    err = out["error"]
                    st.error(err["message"] + (": " + "; ".join(f"{d['field']} {d['issue']}" for d in err.get("details", [])) if err.get("details") else ""))
                else:
                    st.success(f"Created {out['username']}.")
                    st.rerun()
    with c2:
        st.markdown("#### Turn an account on or off")
        pick = st.selectbox("Account", rows, format_func=lambda r: f"{r['username']} ({r['role']})")
        on = bool(pick["active"])
        if st.button("Deactivate" if on else "Activate"):
            out = ui.post(f"/admin/users/{pick['id']}/active", {"active": not on})
            st.error(out["error"]["message"]) if ui.is_error(out) else st.rerun()
