import pandas as pd
import streamlit as st

import uikit as ui

ui.topbar("Policies & Updates", "The rules every request is checked against, and what changed recently", ui.user()["name"])
tab_rules, tab_news = st.tabs(["Current rules", "What's new"])

with tab_rules:
    pols = ui.get("/policies")
    if ui.is_error(pols):
        st.error(pols["error"]["message"])
        st.stop()
    names = {p["service"]: p["name"] for p in pols}
    pick = st.selectbox("Service", list(names), format_func=lambda s: names[s])
    p = next(x for x in pols if x["service"] == pick)
    st.caption(p["description"])
    if not p["has_rules"]:
        st.warning("No rules are published for this service yet. Requests for it are sent to an officer for manual handling.")
    else:
        when = (p["updated_at"] or "")[:10]
        st.markdown(f'**Version {p["version"]}**' + (f" · last updated {when}" if when else "") + (f" · {ui.esc(p['note'])}" if p["note"] else ""),
                    unsafe_allow_html=True)
        st.dataframe(pd.DataFrame([{"Rule": r["id"], "What it requires": r["message"]} for r in p["rules"]]),
                     hide_index=True, width="stretch")

with tab_news:
    items = ui.get("/announcements")
    if not items:
        st.info("Nothing new yet.")
    for a in items:
        icon = "📜" if a["kind"] == "policy" else "📣"
        with st.container(border=True):
            st.markdown(f"{icon} **{ui.esc(a['title'])}**  \n`{a['created_at'][:10]}` · {ui.esc(a['created_by'] or '')}")
            if a["body"]:
                st.write(a["body"])
