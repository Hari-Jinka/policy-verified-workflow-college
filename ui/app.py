"""App shell. Run: streamlit run ui/app.py   (the API must be running)."""
from pathlib import Path

import streamlit as st

import uikit as ui

HERE = Path(__file__).parent

st.set_page_config(page_title="Policy-Verified Workflows", page_icon=str(HERE / "assets_logo.svg"), layout="wide")
ui.inject_css()
st.logo(str(HERE / "assets_logo.svg"), size="large")

st.session_state.setdefault("student_name", "Student")
st.session_state.setdefault("officer_key", ui.DEFAULT_OFFICER_KEY)

nav = st.navigation({
    "Student": [
        st.Page("views/student_home.py", title="Overview", icon=":material/home:", default=True),
        st.Page("views/student_new.py", title="New Request", icon=":material/add:"),
        st.Page("views/student_requests.py", title="My Requests", icon=":material/description:"),
        st.Page("views/student_help.py", title="Help", icon=":material/help:"),
    ],
    "Officer": [
        st.Page("views/officer_console.py", title="Review Console", icon=":material/groups:"),
        st.Page("views/officer_rules.py", title="Rules & Policies", icon=":material/shield:"),
    ],
})

with st.sidebar:
    st.caption(ui.config()["tagline"])
    st.text_input("Your name", key="student_name", max_chars=60)
    with st.expander("Officer access"):
        st.text_input("Officer key", key="officer_key", type="password")
nav.run()
