import httpx
import pandas as pd
import streamlit as st

import uikit as ui

BUCKETS = {"Referred": "referred", "Pending": "pending", "Verified": "verified", "Resolved": "resolved", "All": "all"}

ui.topbar("Officer Review Console", "Requests that need a human decision", "Officer")

try:
    stats = ui.get("/stats", officer=True)
except httpx.HTTPError:
    st.error("Cannot reach the server. Check that the API is running.")
    st.stop()
if ui.is_error(stats):
    st.error(stats["error"]["message"] + ". Enter the officer key in the sidebar (Officer access).")
    st.stop()

c = st.columns(4)
for col, (label, key, tone) in zip(c, [("Total Requests", "total", ""), ("Verified", "verified", "ok"),
                                       ("Pending Review", "pending", "warn"), ("Referred", "referred", "bad")]):
    col.markdown(ui.stat_card(label, stats[key], tone), unsafe_allow_html=True)
st.write("")

left, right = st.columns([1.25, 1.5])
with left:
    st.markdown("#### Requests")
    view = st.segmented_control("Show", list(BUCKETS), default="Referred", label_visibility="collapsed")
    q = st.text_input("Search", placeholder="Search by request ID or name…", label_visibility="collapsed")
    rows = ui.get("/requests", officer=True, bucket=BUCKETS[view or "Referred"], **({"q": q} if q else {}))
    if not rows:
        st.info("Nothing here.")
        st.stop()
    df = pd.DataFrame([{"ID": r["id"], "Student": r["requester"] or "-", "Status": ui.STATUS_LABEL.get(r["status"], r["status"]), "Date": r["created_at"][5:10]}
                       for r in rows])
    event = st.dataframe(df, hide_index=True, width="stretch", on_select="rerun",
                         selection_mode="single-row", key="req_table")
    picked = event.selection.rows if event and event.selection else []
    row = rows[picked[0]] if picked else rows[0]
    st.caption("Click a row to open it." if len(rows) > 1 else "")

rid = row["id"]
t, res = ui.get(f"/requests/{rid}/trace"), ui.get(f"/requests/{rid}")
last = t["rounds"][-1] if t["rounds"] else None
decided = res.get("decision")
with right:
    h1, h2 = st.columns([4, 1])
    h1.markdown(f"#### Request Details — {rid}")
    main, side = st.columns([2.2, 1.1])
    with main:
        tabs = st.tabs(["Overview", "Violations", "Workflow Trace", "Audit Log"])
        with tabs[0]:
            st.markdown(f"**Student:** {ui.esc(t['requester'] or '-')}  \n**Service:** {ui.esc(t['service'] or 'not identified')}  \n"
                        f"**Requested on:** {ui.esc(t['created_at'][:16].replace('T', ' '))} UTC  \n**Status:** "
                        f"{ui.status_pill(res['status'])}", unsafe_allow_html=True)
            st.markdown(f"**Request text:** {ui.esc(t['text'])}", unsafe_allow_html=True)
            if res.get("reason"):
                st.caption("System reason: " + res["reason"])
            if last and last["violations"]:
                st.markdown(ui.violations_html(last["violations"]), unsafe_allow_html=True)
        with tabs[1]:
            if not t["rounds"]:
                st.write("No rounds recorded.")
            for r in t["rounds"]:
                st.markdown(f"**Round {r['round']}**")
                st.markdown(ui.violations_html(r["violations"]) or "Passed all checks.", unsafe_allow_html=True)
        with tabs[2]:
            if t["rounds"]:
                st.markdown(ui.trace_html(t["rounds"]), unsafe_allow_html=True)
                for r in t["rounds"]:
                    with st.expander(f"Raw model output, round {r['round']}"):
                        st.code(r["raw"] or "", language="json")
        with tabs[3]:
            st.dataframe(pd.DataFrame([{"Time": (a["time"] or "")[:19].replace("T", " "), "Event": a["event"]}
                                       for a in t["audit"]]), hide_index=True, width="stretch")
    with side:
        st.markdown("**Applicable Rules**")
        if t["rules"]:
            st.caption(f"Policy {t['rules']['version']}")
            for r in t["rules"]["rules"]:
                st.markdown(f'<div class="pv-rule"><b>{ui.esc(r["id"])}</b>{ui.esc(r["message"])}</div>', unsafe_allow_html=True)
        else:
            st.caption("No rules defined for this service.")
        st.divider()
        if decided:
            st.success(f"{decided['type'].capitalize()} by {decided['by']}: {decided['note']}")
        elif res["status"] in ("referred", "failed"):
            note = st.text_input("Officer note (required)", key=f"note_{rid}", max_chars=500)
            can_release = bool(t["rounds"])
            body = {"note": note, "officer": "Officer"}

            def act(kind):
                out = ui.post(f"/requests/{rid}/{kind}", body, officer=True)
                if ui.is_error(out):
                    st.error(out["error"]["message"])
                else:
                    st.rerun()

            if st.button("Approve & Release", type="primary", disabled=len(note.strip()) < 3 or not can_release,
                         help="Releases the last draft to the student, marked as NOT auto-verified."):
                act("approve")
            if st.button("Resolve Manually", disabled=len(note.strip()) < 3,
                         help="You handled it outside the system. Nothing is released."):
                act("resolve")
        else:
            st.caption("No action needed.")
