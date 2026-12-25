import pandas as pd
import streamlit as st

import uikit as ui

ui.topbar("Rules & Policies", "The written rules the checker enforces (read-only)", "Officer")
services = ui.get("/services")
pick = st.selectbox("Service", [s["id"] for s in services], format_func=lambda i: next(s["name"] for s in services if s["id"] == i))
info = ui.get(f"/services/{pick}/rules")
if ui.is_error(info):
    st.warning("No rules have been defined for this service yet, so requests for it are always referred to an officer.")
else:
    st.caption(f"Policy version: {info['version']}")
    st.dataframe(pd.DataFrame(info["rules"]).rename(columns={"id": "Rule", "type": "Type", "message": "What it requires"}),
                 hide_index=True, width="stretch")
