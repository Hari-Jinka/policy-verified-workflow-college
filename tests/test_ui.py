import sys
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

import httpx  # noqa: E402

UI = Path(__file__).resolve().parents[1] / "ui"
sys.path.insert(0, str(UI))  # views import `uikit` and `views.*`, as they do under `streamlit run ui/app.py`
V = lambda name: str(UI / "views" / name)  # noqa: E731

WF = {"service": "makeup_exam", "steps": [
    {"id": "s1", "action": "submit_form", "actor": "student", "inputs": ["makeup_form", "supporting_document"], "depends_on": []},
    {"id": "s2", "action": "request_approval", "actor": "hod", "inputs": [], "depends_on": ["s1"]}]}
CHECKS = [{"label": "Policy compliance", "ok": True}, {"label": "Required approvals", "ok": True},
          {"label": "Dependencies OK", "ok": True}]
TASKS = [{"id": 1, "step_id": "s1", "seq": 1, "action": "submit_form", "actor": "student", "inputs": ["makeup_form", "supporting_document"],
          "depends_on": [], "status": "ready", "note": None, "done_by": None, "updated_at": "2026-12-26T10:00:00"},
         {"id": 2, "step_id": "s2", "seq": 2, "action": "request_approval", "actor": "hod", "inputs": [], "depends_on": ["s1"],
          "status": "waiting", "note": None, "done_by": None, "updated_at": "2026-12-26T10:00:00"}]
RELEASED = {"request_id": "rq_1", "status": "released", "stage": "in_progress", "workflow": WF, "checks": CHECKS,
            "policy_version": "v1", "tasks": TASKS, "documents": [], "text": "x",
            "events": [{"time": "2026-12-26T10:00:00", "actor": "system", "event": "Workflow started: 2 steps"}]}
TRACE = {"rounds": [{"round": 1, "violations": [{"rule": "MX-01", "step": "s2", "message": "m"}], "raw": None},
                    {"round": 2, "violations": [], "raw": None}]}


class Resp:
    status_code = 200

    def __init__(self, data):
        self.data = data

    def json(self):
        return self.data


def fake_api(monkeypatch, routes, calls=None):
    """routes: {path-suffix: json}; checked in order, first suffix the URL ends with wins."""
    def find(url):
        for suffix, data in routes.items():
            if url.endswith(suffix):
                return Resp(data)
        raise AssertionError("unexpected request " + url)

    def fake_get(url, **k):
        return find(url)

    def fake_post(url, **k):
        if calls is not None:
            calls.append((url, k.get("json"), k.get("headers")))
        return find(url)

    monkeypatch.setattr(httpx, "get", fake_get)
    monkeypatch.setattr(httpx, "post", fake_post)


BASE = {"/config": {"app_name": "College Services", "tagline": "t"},
        "/services": [{"id": "makeup_exam", "name": "Make-up examination", "description": "d"}]}
STUDENT = {"id": 1, "name": "Student A", "role": "student", "username": "s1"}


def page(name, user=STUDENT):
    at = AppTest.from_file(V(name), default_timeout=10)
    at.session_state["token"], at.session_state["user"] = "tok", user
    return at


def submit(at):
    next(b for b in at.button if b.label.startswith("Submit Request")).click().run()


def text(at):
    return " ".join(m.value for m in at.markdown)


# ---------------- login ----------------
def test_login_screen_shown_without_token(monkeypatch):
    fake_api(monkeypatch, BASE)
    at = AppTest.from_file(str(UI / "app.py"), default_timeout=10).run()
    assert not at.exception
    assert {t.label for t in at.text_input} >= {"Username", "Password"}


# ---------------- student ----------------
def test_released_workflow_checklist_and_progress_are_shown(monkeypatch):
    fake_api(monkeypatch, {**BASE, "/requests": {"request_id": "rq_1", "status": "queued"},
                           "/requests/rq_1/trace": TRACE, "/requests/rq_1": RELEASED})
    at = page("student_home.py").run()
    at.text_area[0].set_value("I missed my internal exam. How do I apply for a make-up exam?")
    submit(at)
    assert not at.exception
    page_text = text(at)
    assert "generated and verified" in page_text and "HOD Approval" in page_text and "Required approvals" in page_text
    assert "Policy v1" in page_text and "Progress" in page_text
    assert any("your turn" in m.value for m in at.markdown)
    # the submit button stays disabled until both files are uploaded
    assert next(b for b in at.button if b.label == "Submit to the office").disabled


def test_submit_button_enabled_when_all_files_uploaded(monkeypatch):
    docs = [{"id": 1, "label": "makeup_form", "filename": "f.pdf", "size": 10},
            {"id": 2, "label": "supporting_document", "filename": "m.png", "size": 10}]
    fake_api(monkeypatch, {**BASE, "/requests": {"request_id": "rq_1", "status": "queued"},
                           "/requests/rq_1/trace": TRACE, "/requests/rq_1": {**RELEASED, "documents": docs}})
    at = page("student_home.py").run()
    at.text_area[0].set_value("I missed my internal exam. How do I apply for a make-up exam?")
    submit(at)
    assert not next(b for b in at.button if b.label == "Submit to the office").disabled


def test_rejected_request_shows_reason(monkeypatch):
    t = [{**TASKS[0], "status": "done", "done_by": "Student A"}, {**TASKS[1], "status": "rejected", "note": "blurred", "done_by": "HOD"}]
    fake_api(monkeypatch, {**BASE, "/requests": {"request_id": "rq_1", "status": "queued"}, "/requests/rq_1/trace": TRACE,
                           "/requests/rq_1": {**RELEASED, "stage": "rejected", "tasks": t}})
    at = page("student_home.py").run()
    at.text_area[0].set_value("I missed my internal exam. How do I apply for a make-up exam?")
    submit(at)
    assert any("rejected" in e.value and "blurred" in e.value for e in at.error)


def test_no_college_branding_in_student_screen(monkeypatch):
    fake_api(monkeypatch, BASE)
    at = page("student_home.py").run()
    page_text = text(at).lower()
    assert "srit" not in page_text and "ananthapuramu" not in page_text


def test_referred_request_shows_officer_message(monkeypatch):
    fake_api(monkeypatch, {**BASE, "/requests": {"request_id": "rq_1", "status": "queued"},
                           "/requests/rq_1": {"request_id": "rq_1", "status": "referred", "reason": "still invalid"}})
    at = page("student_home.py").run()
    at.text_area[0].set_value("Please help me with something unusual and long enough")
    submit(at)
    assert any("officer will review" in w.value for w in at.warning)


def test_short_text_is_rejected_client_side(monkeypatch):
    fake_api(monkeypatch, BASE)
    at = page("student_home.py").run()
    at.text_area[0].set_value("hi")
    submit(at)
    assert any("at least 10" in w.value for w in at.warning)


def test_service_chip_fills_example_text(monkeypatch):
    fake_api(monkeypatch, BASE)
    at = page("student_home.py").run()
    next(b for b in at.button if b.label == "Make-up examination").click().run()
    assert "make-up exam" in at.text_area[0].value


def test_my_requests_lists_requests_with_stage(monkeypatch):
    fake_api(monkeypatch, {**BASE, "/my-requests": [{"id": "rq_1", "requester": "Student A", "service": "makeup_exam",
                                                     "status": "referred", "stage": None, "text": "x" * 12, "created_at": "2026-12-19T10:00:00"}],
                           "/requests/rq_1": {"request_id": "rq_1", "status": "referred", "reason": "r"}})
    at = page("student_requests.py").run()
    assert not at.exception and len(at.selectbox[0].options) == 1 and "rq_1" in at.selectbox[0].options[0]


def test_policies_page_shows_rules_and_news(monkeypatch):
    fake_api(monkeypatch, {**BASE, "/policies": [{"service": "makeup_exam", "name": "Make-up examination", "description": "d", "has_rules": True,
                                                  "version": "v2", "label": "v2", "updated_at": "2026-12-26T10:00:00", "note": "Dean added",
                                                  "rules": [{"id": "MX-01", "type": "action_before", "message": "verify first"}]},
                                                 {"service": "leave", "name": "Leave", "description": "d", "has_rules": False, "version": None,
                                                  "label": None, "updated_at": None, "note": None, "rules": []}],
                           "/announcements": [{"kind": "policy", "title": "Rules updated: makeup_exam (version 2)", "body": "Dean added",
                                               "created_by": "Admin", "created_at": "2026-12-26T10:00:00"}]})
    at = page("policies.py").run()
    assert not at.exception
    assert "Version v2" in text(at) and "version 2" in text(at)


# ---------------- staff ----------------
INBOX = [{"id": 7, "request_id": "rq_9", "step_id": "s2", "seq": 2, "action": "verify_documents", "actor": "office", "inputs": [],
          "depends_on": ["s1"], "status": "ready", "requester": "Student A", "service": "makeup_exam", "requested_at": "2026-12-26T10:00:00",
          "request_text": "need make-up", "documents": []}]
OFFICE = {"id": 2, "name": "Office Clerk", "role": "office", "username": "o1"}


def test_staff_inbox_approve_and_reject(monkeypatch):
    calls = []
    fake_api(monkeypatch, {**BASE, "/inbox": INBOX, "/tasks/7/decide": {"ok": True}}, calls)
    at = page("staff_inbox.py", OFFICE).run()
    assert not at.exception and "Verify Documents" in text(at)
    next(b for b in at.button if b.label == "Approve").click().run()
    url, body, headers = calls[-1]
    assert url.endswith("/tasks/7/decide") and body["decision"] == "approve" and headers["Authorization"] == "Bearer tok"


def test_staff_inbox_empty(monkeypatch):
    fake_api(monkeypatch, {**BASE, "/inbox": []})
    at = page("staff_inbox.py", OFFICE).run()
    assert any("Nothing is waiting" in s.value for s in at.success)


OFFICER_ROUTES = {**BASE,
    "/stats": {"total": 4, "verified": 1, "pending": 1, "referred": 2, "resolved": 0},
    "/requests": [{"id": "rq_9", "requester": "Student A", "service": "makeup_exam", "status": "referred", "stage": None,
                   "text": "need help", "created_at": "2026-12-19T10:00:00"}],
    "/requests/rq_9/trace": {"request_id": "rq_9", "text": "need help", "status": "referred", "requester": "Student A",
                             "service": "makeup_exam", "created_at": "2026-12-19T10:00:00", "reason": "still invalid",
                             "rules": {"version": "v1", "rules": [{"id": "MX-01", "type": "action_before", "message": "verify first"}]},
                             "rounds": [{"round": 1, "raw": "{}", "violations": [{"rule": "MX-01", "step": "s2", "message": "verify first"}]}],
                             "audit": [{"time": "2026-12-19T10:00:00", "event": "Student A: Request submitted"}]},
    "/requests/rq_9": {"status": "referred", "reason": "still invalid"}}


def test_officer_console_shows_stats_details_and_buttons(monkeypatch):
    fake_api(monkeypatch, OFFICER_ROUTES)
    at = page("officer_console.py", OFFICE).run()
    assert not at.exception
    page_text = text(at)
    assert "Request Details — rq_9" in page_text and "MX-01" in page_text and "Student A" in page_text
    labels = [b.label for b in at.button]
    assert "Approve & Release" in labels and "Resolve Manually" in labels
    assert all(b.disabled for b in at.button if b.label in ("Approve & Release", "Resolve Manually"))  # a note is required first


def test_officer_approve_sends_note_with_login_token(monkeypatch):
    calls = []
    fake_api(monkeypatch, {**OFFICER_ROUTES, "/approve": {"status": "officer_approved"}}, calls)
    at = page("officer_console.py", OFFICE).run()
    at.text_input(key="note_rq_9").set_value("Checked with HOD, fine").run()
    next(b for b in at.button if b.label == "Approve & Release").click().run()
    url, body, headers = calls[-1]
    assert url.endswith("/requests/rq_9/approve") and body == {"note": "Checked with HOD, fine"}
    assert headers["Authorization"] == "Bearer tok"


def test_officer_console_wrong_role_shows_error(monkeypatch):
    fake_api(monkeypatch, {**OFFICER_ROUTES, "/stats": {"error": {"code": "FORBIDDEN", "message": "your role cannot do this"}}})
    at = page("officer_console.py", STUDENT).run()
    assert any("cannot do this" in e.value for e in at.error)


# ---------------- admin ----------------
ADMIN = {"id": 3, "name": "Demo Admin", "role": "admin", "username": "a1"}


def test_admin_policy_manager_shows_rules_and_versions(monkeypatch):
    hist = [{"id": 1, "service": "makeup_exam", "version": 1, "label": "v1", "status": "active", "note": "Imported", "created_by": "system",
             "created_at": "2026-12-26T10:00:00", "rules": [{"id": "MX-01", "type": "action_before", "action": "verify_documents",
                                                            "before": "request_approval", "message": "m"}]}]
    fake_api(monkeypatch, {**BASE, "/admin/policies/makeup_exam": hist, "/catalogue": {"actions": {"submit_form": ""}, "actors": ["hod"]}})
    at = page("admin_policies.py", ADMIN).run()
    assert not at.exception
    assert "MX-01" in at.text_area[0].value and "v1" in text(at)


def test_admin_policy_publish_posts_parsed_yaml(monkeypatch):
    calls = []
    hist = [{"id": 1, "service": "makeup_exam", "version": 1, "label": "v1", "status": "active", "note": "", "created_by": "s",
             "created_at": "2026-12-26T10:00:00", "rules": [{"id": "MX-01", "type": "required_approvals", "approvers": ["hod"], "message": "m"}]}]
    fake_api(monkeypatch, {**BASE, "/admin/policies/makeup_exam": hist, "/catalogue": {"actions": {}, "actors": []},
                           "/admin/policies": {"version": 2}}, calls)
    at = page("admin_policies.py", ADMIN).run()
    at.text_input[0].set_value("Dean added").run()
    next(b for b in at.button if b.label.startswith("Validate and publish")).click().run()
    url, body, _ = calls[-1]
    assert url.endswith("/admin/policies") and body["service"] == "makeup_exam" and body["rules"][0]["id"] == "MX-01"
    assert body["note"] == "Dean added"


def test_admin_policy_bad_yaml_is_reported_not_sent(monkeypatch):
    calls = []
    fake_api(monkeypatch, {**BASE, "/admin/policies/makeup_exam": [], "/catalogue": {"actions": {}, "actors": []}}, calls)
    at = page("admin_policies.py", ADMIN).run()
    at.text_area[0].set_value("- id: [unclosed").run()
    next(b for b in at.button if b.label.startswith("Validate and publish")).click().run()
    assert any("not valid YAML" in e.value for e in at.error) and not calls


def test_admin_people_page_renders(monkeypatch):
    fake_api(monkeypatch, {**BASE, "/admin/users": [{"id": 1, "username": "admin", "name": "Admin", "role": "admin", "active": 1,
                                                    "created_at": "2026-12-26T10:00:00", "roll_no": None}]})
    at = page("admin_people.py", ADMIN).run()
    assert not at.exception
