"""Shared look-and-feel and API helpers for every screen. No college-specific names or logos live here:
the display name comes from the API (APP_NAME env var)."""
import html
import os

import httpx
import streamlit as st

API = os.getenv("API_URL", "http://127.0.0.1:8000/api/v1")
TERMINAL = ("released", "referred", "failed", "officer_approved", "resolved")
UPLOAD_TYPES = ["pdf", "png", "jpg", "jpeg", "docx"]
ROLE_LABEL = {"student": "Student", "faculty": "Faculty", "office": "Office", "class_advisor": "Class Advisor", "hod": "HOD",
              "dean": "Dean", "warden": "Warden", "lab_incharge": "Lab In-charge", "admin": "Admin"}
TASK_ICON = {"done": "✅", "ready": "⏳", "waiting": "⏸️", "rejected": "❌", "cancelled": "⛔"}
STAGE_LABEL = {"in_progress": "In progress", "completed": "Completed", "rejected": "Rejected"}

ACTOR_SHORT = {"student": "Student", "office": "Office", "class_advisor": "Class Advisor", "hod": "HOD",
               "dean": "Dean", "warden": "Warden", "system": "System", "faculty": "Faculty",
               "lab_incharge": "Lab In-charge"}
ACTION_LABEL = {"submit_form": "Submit Form", "verify_documents": "Verify Documents",
                "request_approval": "Approval", "notify_student": "Notify Student",
                "confirm_availability": "Confirm Availability", "notify_requester": "Notify Requester"}
STATUS_LABEL = {"released": "Verified", "officer_approved": "Approved by officer", "resolved": "Resolved",
                "referred": "Referred", "failed": "Failed", "queued": "Queued", "running": "Checking"}
STATUS_CLASS = {"released": "ok", "officer_approved": "ok", "resolved": "ok", "referred": "bad", "failed": "bad",
                "queued": "warn", "running": "warn"}
EXAMPLES = {
    "makeup_exam": "I missed my internal exam because I was unwell. How do I apply for a make-up exam?",
    "bonafide": "I need a bonafide certificate for a bank loan application.",
    "leave": "I need to apply for leave for three days because of a family function.",
    "hostel_change": "I want to change my hostel room because of a roommate issue.",
    "lab_booking": "I am a faculty member and need to book the computer lab on Friday from 10 am to 1 pm for a practical class.",
    "fee_concession": "I would like to apply for a fee concession because of financial difficulty.",
}

CSS = """
<style>
#MainMenu, footer {visibility:hidden;}
.block-container {padding-top: 1.2rem; max-width: 1200px;}
.pv-top {display:flex; justify-content:space-between; align-items:center; padding-bottom:.6rem;
         border-bottom:1px solid #dbe8e5; margin-bottom:1rem;}
.pv-top h1 {font-size:1.35rem; margin:0; line-height:1.2;} .pv-top p {margin:0; color:#4b6a67; font-size:.95rem;}
.pv-user {display:flex; align-items:center; gap:.6rem; font-weight:600;}
.pv-avatar {width:38px; height:38px; border-radius:50%; background:#0f6b66; color:#fff; display:flex;
            align-items:center; justify-content:center; font-weight:700; font-size:.9rem;}
.pv-banner {background:linear-gradient(100deg,#c8ebe3 0%,#e6f6f2 55%,#f5faf9 100%); border:1px solid #cfe6e0;
            border-radius:12px; padding:1.1rem 1.4rem; display:flex; align-items:center; gap:1.2rem; margin-bottom:1rem;}
.pv-banner h2 {margin:0; font-size:1.5rem; color:#0b4f4b;} .pv-banner p {margin:.2rem 0 0; color:#12302f;}
.pv-banner img {width:64px; height:64px;}
.pv-card {background:#fff; border:1px solid #dbe8e5; border-radius:12px; padding:1rem 1.2rem; margin-bottom:1rem;}
.pv-result-ok {background:#eaf7ee; border:1px solid #bfe3c9; border-radius:12px; margin-bottom:1rem; overflow:hidden;}
.pv-result-warn {background:#fff6e5; border:1px solid #f0d9a4; border-radius:12px; margin-bottom:1rem; overflow:hidden;}
.pv-result-head {display:flex; justify-content:space-between; align-items:center; padding:.8rem 1.2rem;
                 font-weight:700; font-size:1.05rem;}
.pv-result-body {background:#fff; padding:1rem 1.2rem; display:flex; gap:1.5rem;}
.pv-badge {display:inline-block; border-radius:999px; padding:.15rem .7rem; font-size:.8rem; font-weight:600;
           border:1px solid #bfe3c9; background:#fff; color:#17703a; margin-left:.4rem;}
.pv-badge.plain {color:#12302f; border-color:#dbe8e5; background:#f5faf9;}
.pv-badge.warnb {color:#8a5a00; border-color:#f0d9a4; background:#fff;}
.pv-steps {display:flex; flex:1; align-items:flex-start; justify-content:space-between;}
.pv-step {flex:1; text-align:center; position:relative; padding:0 .2rem;}
.pv-step .n {width:28px; height:28px; border-radius:50%; background:#14867d; color:#fff; font-weight:700;
             display:inline-flex; align-items:center; justify-content:center; font-size:.85rem;}
.pv-step .n.bad {background:#d9372b;} .pv-step .n.info {background:#2f7de1;}
.pv-step .t {font-size:.88rem; margin-top:.35rem; line-height:1.25;}
.pv-step:not(:last-child)::after {content:"\\2192"; position:absolute; right:-.45rem; top:.15rem; color:#8aa6a2;}
.pv-checks {border-left:1px solid #dbe8e5; padding-left:1.2rem; min-width:210px;}
.pv-checks h4 {margin:0 0 .4rem; font-size:1rem;}
.pv-chk {font-size:.9rem; margin:.25rem 0;} .pv-chk .i {display:inline-block; width:1.2rem; font-weight:700;}
.pv-chk .i.ok {color:#1e9e52;} .pv-chk .i.no {color:#d9372b;}
.pv-stat {display:flex; align-items:center; gap:.8rem; border-radius:12px; padding:.8rem 1rem; border:1px solid #dbe8e5; background:#fff;}
.pv-stat .v {font-size:1.6rem; font-weight:700; line-height:1;} .pv-stat .l {font-size:.85rem; color:#4b6a67;}
.pv-stat.ok {background:#eaf7ee;} .pv-stat.warn {background:#fff6e5;} .pv-stat.bad {background:#fdeceb;}
.pv-viol {background:#fdeceb; border:1px solid #f3c5c1; border-radius:10px; padding:.7rem 1rem; margin:.6rem 0;}
.pv-viol b {color:#b3261e;} .pv-viol ul {margin:.3rem 0 0 1.1rem; padding:0;}
.pv-pill {display:inline-block; border-radius:6px; padding:.05rem .5rem; font-size:.78rem; font-weight:600;}
.pv-pill.ok {background:#dff3e5; color:#17703a;} .pv-pill.bad {background:#fbd9d6; color:#b3261e;}
.pv-pill.warn {background:#ffe9bd; color:#8a5a00;}
.pv-rule {font-size:.88rem; margin-bottom:.6rem;} .pv-rule b {display:block;}
.st-key-chips button {border-radius:999px; padding:.15rem .9rem; font-size:.85rem; background:#eef6f4;}
[data-testid="stSidebarNav"] ul {padding-top:.4rem;}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def esc(x):
    return html.escape(str(x))


# ---- API helpers (call httpx.* at call time so tests can monkeypatch) --------------------------
def auth_headers():
    tok = st.session_state.get("token")
    return {"Authorization": f"Bearer {tok}"} if tok else None


def _check(r):
    """An expired or missing login sends the person back to the login screen."""
    if getattr(r, "status_code", 200) == 401 and st.session_state.get("token"):
        for k in ("token", "user"):
            st.session_state.pop(k, None)
        st.rerun()
    return r


def get(path, **params):
    return _check(httpx.get(f"{API}{path}", params=params or None, headers=auth_headers(), timeout=10)).json()


def get_bytes(path):
    r = _check(httpx.get(f"{API}{path}", headers=auth_headers(), timeout=30))
    return r.content if getattr(r, "status_code", 200) == 200 else None


def post(path, body=None):
    return _check(httpx.post(f"{API}{path}", json=body if body is not None else {}, headers=auth_headers(), timeout=10)).json()


def upload(path, label, filename, data):
    r = httpx.post(f"{API}{path}", data={"label": label}, files={"file": (filename, data)}, headers=auth_headers(), timeout=60)
    return _check(r).json()


def user():
    return st.session_state.get("user") or {"name": "Guest", "role": "guest", "id": None}


def config():
    if "cfg" not in st.session_state:
        try:
            st.session_state.cfg = get("/config")
        except Exception:
            return {"app_name": "College Services", "tagline": "Smart Workflows. Better Services."}
    return st.session_state.cfg


def is_error(data):
    return isinstance(data, dict) and "error" in data


# ---- small renderers -----------------------------------------------------------------------------
def topbar(title, subtitle, user):
    initials = "".join(w[0] for w in user.split()[:2]).upper() or "U"
    st.markdown(f'<div class="pv-top"><div><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>'
                f'<div class="pv-user"><div class="pv-avatar">{esc(initials)}</div>Hello, {esc(user)}</div></div>',
                unsafe_allow_html=True)


def stat_card(label, value, tone=""):
    return f'<div class="pv-stat {tone}"><div><div class="v">{esc(value)}</div><div class="l">{esc(label)}</div></div></div>'


def status_pill(status):
    return f'<span class="pv-pill {STATUS_CLASS.get(status, "warn")}">{esc(STATUS_LABEL.get(status, status))}</span>'


def step_title(s):
    if s["action"] == "request_approval":
        return f'{ACTOR_SHORT.get(s["actor"], s["actor"])} Approval', ""
    sub = "" if s["action"] in ("notify_student", "notify_requester") else ACTOR_SHORT.get(s["actor"], s["actor"])
    return ACTION_LABEL.get(s["action"], s["action"]), sub


def stepper_html(workflow):
    parts = []
    for i, s in enumerate(workflow["steps"], 1):
        title, sub = step_title(s)
        label = esc(title) + (f"<br>({esc(sub)})" if sub else "")
        parts.append(f'<div class="pv-step"><span class="n">{i}</span><div class="t">{label}</div></div>')
    return '<div class="pv-steps">' + "".join(parts) + "</div>"


def checklist_html(checks):
    rows = "".join(f'<div class="pv-chk"><span class="i {"ok" if c["ok"] else "no"}">{"✓" if c["ok"] else "✗"}</span>'
                   f'{esc(c["label"])}</div>' for c in checks)
    return f'<div class="pv-checks"><h4>Checklist</h4>{rows}</div>'


def trace_html(rounds):
    """Draft (LLM) -> Violation (Rules) -> Repaired Draft (LLM) ... as a horizontal flow."""
    parts = []
    for r in rounds:
        title = "Draft (LLM)" if r["round"] == 1 else "Repaired Draft (LLM)"
        parts.append(f'<div class="pv-step"><span class="n {"bad" if r["violations"] else ""}">'
                     f'{"!" if r["violations"] else "✓"}</span><div class="t">{esc(title)}<br>'
                     f'{"Violation (Rules)" if r["violations"] else "Passed (Rules)"}</div></div>')
    return '<div class="pv-steps" style="margin-bottom:1.6rem">' + "".join(parts) + "</div>"


def violations_html(violations):
    if not violations:
        return ""
    items = "".join(f'<li>{esc(v["rule"])}: {esc(v["message"])}</li>' for v in violations)
    return f'<div class="pv-viol"><b>⚠ Policy violations found:</b><ul>{items}</ul></div>'


def show_tracking(res):
    """Live progress of a released workflow: who has done what, what is next, and (for the requester) uploads."""
    tasks, rid = res["tasks"], res["request_id"]
    me, total = user(), len(res["tasks"])
    done = sum(t["status"] == "done" for t in tasks)
    stage = res.get("stage")
    st.markdown("#### Progress")
    if stage == "completed":
        st.success("All steps are complete.")
    elif stage == "rejected":
        bad = next((t for t in tasks if t["status"] == "rejected"), None)
        st.error("Your request was rejected" + (f" at **{step_title(bad)[0]}**: {bad['note']}" if bad else "."))
    st.progress(done / total if total else 0, text=f"{done} of {total} steps done")
    for t in tasks:
        title, _ = step_title(t)
        who = ROLE_LABEL.get(t["actor"], t["actor"].title()) if t["actor"] != "system" else "Automatic"
        if t["status"] == "ready":
            state = "your turn" if t["actor"] in ("student", "faculty") else f"waiting for {who}"
        else:
            state = {"done": "done", "waiting": "not started", "rejected": "rejected", "cancelled": "cancelled"}[t["status"]]
        with st.container(border=True):
            st.markdown(f"{TASK_ICON[t['status']]} **{t['seq']}. {esc(title)}** · {esc(who)} · _{state}_")
            if t["status"] == "done" and t["done_by"] and t["actor"] != "system":
                st.caption(f"Done by {t['done_by']}" + (f": {t['note']}" if t["note"] else ""))
            if t["status"] == "rejected":
                st.caption(f"Rejected by {t['done_by']}: {t['note']}")
            if t["status"] == "ready" and t["actor"] in ("student", "faculty") and me["role"] in ("student", "faculty"):
                _upload_panel(res, t)
    with st.expander("Timeline"):
        for e in reversed(res["events"]):
            st.write(f"`{e['time'][:16].replace('T', ' ')}` **{e['actor']}**: {e['event']}")


def _upload_panel(res, task):
    rid = res["request_id"]
    have = {}
    for d in res.get("documents", []):
        have[d["label"]] = d
    n = st.session_state.setdefault("upload_n", 0)
    st.markdown("**Upload what this step needs** (PDF, PNG, JPG or DOCX, up to 5 MB each)")
    for label in task["inputs"]:
        c1, c2 = st.columns([3, 1])
        if label in have:
            c1.markdown(f"✅ `{label}`: {esc(have[label]['filename'])} ({have[label]['size'] // 1024 + 1} KB)")
        else:
            c1.markdown(f"⬜ `{label}`: not uploaded yet")
        box = st.expander(f"Replace {label}") if label in have else st.container()
        with box:
            f = st.file_uploader(f"Choose a file for {label}", type=UPLOAD_TYPES, key=f"up_{rid}_{label}_{n}",
                                 label_visibility="collapsed")
            if f is not None and st.button(("Replace" if label in have else "Upload") + f" {label}", key=f"upb_{rid}_{label}_{n}"):
                out = upload(f"/requests/{rid}/documents", label, f.name, f.getvalue())
                if is_error(out):
                    st.error(out["error"]["message"])
                else:
                    st.session_state.upload_n = n + 1
                    st.rerun()
    missing = [i for i in task["inputs"] if i not in have]
    if st.button("Submit to the office", type="primary", disabled=bool(missing), key=f"sub_{rid}_{task['id']}",
                 help="Enabled when every file is uploaded"):
        out = post(f"/tasks/{task['id']}/submit")
        if is_error(out):
            st.error(out["error"]["message"])
        else:
            st.rerun()


def show_result(rid):
    """The student-facing result for one request: verified workflow, checklist, live progress, repair rounds."""
    res = get(f"/requests/{rid}")
    if is_error(res):
        st.error(res["error"]["message"])
        return
    status = res["status"]
    if "workflow" in res:
        wf, override = res["workflow"], res.get("override")
        cls = "pv-result-warn" if override else "pv-result-ok"
        head = ("Approved by an officer — not auto-verified" if override
                else "Your workflow has been generated and verified!")
        badges = ('<span class="pv-badge warnb">Officer override</span>' if override
                  else '<span class="pv-badge">🛡 AI-drafted · Rule-verified</span>')
        if res.get("policy_version"):
            badges += f'<span class="pv-badge plain">Policy {esc(res["policy_version"])}</span>'
        st.markdown(f'<div class="{cls}"><div class="pv-result-head"><span>{"⚠" if override else "✔"} {esc(head)}</span>'
                    f'<span>{badges}</span></div><div class="pv-result-body">'
                    f'<div style="flex:1"><b>Generated Workflow</b><br><br>{stepper_html(wf)}</div>'
                    f'{checklist_html(res["checks"])}</div></div>', unsafe_allow_html=True)
        if override and res.get("decision"):
            st.warning(f'Officer note: {res["decision"]["note"]}')
        if res.get("tasks"):
            show_tracking(res)
        trace = get(f"/requests/{rid}/trace")
        if not is_error(trace):
            with st.expander("How the assistant got here (repair rounds)"):
                st.markdown(trace_html(trace["rounds"]), unsafe_allow_html=True)
                for r in trace["rounds"]:
                    if r["violations"]:
                        st.markdown(f"**Round {r['round']}: rejected**")
                        for v in r["violations"]:
                            st.write(f"- {v['rule']} (step {v['step']}): {v['message']}")
                    else:
                        st.markdown(f"**Round {r['round']}: passed all checks**")
    elif status == "resolved":
        st.success("An officer handled this request directly. " + (res.get("decision") or {}).get("note", ""))
    elif status == "referred":
        st.warning("This request could not be verified automatically, so an officer will review it. "
                   + (res.get("reason") or ""))
    elif status in ("queued", "running"):
        st.info("Still checking your request. Open My Requests in a moment.")
    else:
        st.error("Something went wrong. Please try again.")
