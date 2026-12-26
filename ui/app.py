"""App shell: login first, then a menu that depends on your role.
Run: streamlit run ui/app.py   (the API must be running)"""
from pathlib import Path

import httpx
import streamlit as st

import uikit as ui

HERE = Path(__file__).parent

st.set_page_config(page_title="Policy-Verified Workflows", page_icon=str(HERE / "assets_logo.svg"), layout="wide")
ui.inject_css()
st.logo(str(HERE / "assets_logo.svg"), size="large")


def login_screen():
    cfg = ui.config()
    st.markdown(f"## {ui.esc(cfg['app_name'])}")
    st.caption("Policy-Verified AI Workflow Generation for College Administrative Services")
    t_login, t_reg = st.tabs(["Log in", "New student account"])
    with t_login:
        with st.form("login"):
            u = st.text_input("Username")
            p = st.text_input("Password", type="password")
            if st.form_submit_button("Log in", type="primary"):
                try:
                    r = httpx.post(f"{ui.API}/auth/login", json={"username": u, "password": p}, timeout=10)
                except httpx.HTTPError:
                    st.error("Cannot reach the server. Check that the API is running.")
                    return
                if r.status_code == 200:
                    st.session_state.token, st.session_state.user = r.json()["token"], r.json()["user"]
                    st.rerun()
                st.error(r.json()["error"]["message"])
    with t_reg:
        st.caption("Faculty, office staff, approvers and admins get their accounts from the administrator.")
        with st.form("register"):
            name = st.text_input("Full name")
            roll = st.text_input("Roll number (optional)")
            u = st.text_input("Choose a username")
            p = st.text_input("Choose a password (at least 8 characters)", type="password")
            if st.form_submit_button("Create account"):
                try:
                    r = httpx.post(f"{ui.API}/auth/register", json={"username": u, "name": name, "password": p,
                                                                     "roll_no": roll or None}, timeout=10)
                except httpx.HTTPError:
                    st.error("Cannot reach the server. Check that the API is running.")
                    return
                if r.status_code == 201:
                    st.success("Account created. Switch to the Log in tab.")
                else:
                    err = r.json()["error"]
                    st.error(err["message"] + (": " + "; ".join(f"{d['field']} {d['issue']}" for d in err.get("details", [])) if err.get("details") else ""))


if not st.session_state.get("token"):
    login_screen()
    st.stop()

me = ui.user()
P = st.Page
policies = P("views/policies.py", title="Policies & Updates", icon=":material/gavel:")
if me["role"] in ("student", "faculty"):
    menu = {"Services": [
        P("views/student_home.py", title="Overview", icon=":material/home:", default=True),
        P("views/student_new.py", title="New Request", icon=":material/add:"),
        P("views/student_requests.py", title="My Requests", icon=":material/description:"),
        policies,
        P("views/student_help.py", title="Help", icon=":material/help:"),
    ]}
elif me["role"] == "admin":
    menu = {"Review": [P("views/officer_console.py", title="Review Console", icon=":material/groups:", default=True), policies],
            "Administration": [P("views/admin_policies.py", title="Policy Manager", icon=":material/rule:"),
                               P("views/admin_people.py", title="Notices & Users", icon=":material/manage_accounts:")]}
else:  # office and the approving roles
    review = [P("views/staff_inbox.py", title="My Tasks", icon=":material/inbox:", default=True)]
    if me["role"] == "office":
        review.append(P("views/officer_console.py", title="Review Console", icon=":material/groups:"))
    menu = {"Work": review + [policies]}

nav = st.navigation(menu)
with st.sidebar:
    st.caption(ui.config()["tagline"])
    st.markdown(f"**{ui.esc(me['name'])}**  \n{ui.ROLE_LABEL.get(me['role'], me['role'])}")
    if st.button("Log out"):
        try:
            httpx.post(f"{ui.API}/auth/logout", headers=ui.auth_headers(), timeout=10)
        except httpx.HTTPError:
            pass
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()
nav.run()
