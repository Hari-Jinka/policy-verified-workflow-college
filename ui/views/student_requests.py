import pandas as pd
import streamlit as st

import uikit as ui

ui.topbar("My Requests", "Everything you have submitted, with live progress", ui.user()["name"])
try:
    rows = ui.get("/my-requests")
except Exception:
    rows = []
    st.error("Cannot reach the server. Check that the API is running.")
if not rows:
    st.info("No requests yet. Use New Request to create one.")
else:
    labels = {r["id"]: f'{r["id"]} · {ui.STAGE_LABEL.get(r["stage"]) or ui.STATUS_LABEL.get(r["status"], r["status"])} · {r["created_at"][:10]}' for r in rows}
    st.dataframe(pd.DataFrame([{"ID": r["id"], "Service": r["service"] or "-",
                                "Status": ui.STAGE_LABEL.get(r["stage"]) or ui.STATUS_LABEL.get(r["status"], r["status"]),
                                "Date": r["created_at"][:10]} for r in rows]),
                 hide_index=True, width="stretch")
    pick = st.selectbox("Open a request", [r["id"] for r in rows], format_func=lambda i: labels[i])
    st.caption(next(r["text"] for r in rows if r["id"] == pick))
    ui.show_result(pick)
