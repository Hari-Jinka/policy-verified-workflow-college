import sys
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

import httpx  # noqa: E402

UI = Path(__file__).resolve().parents[1] / "ui"
sys.path.insert(0, str(UI))  # views import `uikit` and `views.*`, as they do under `streamlit run ui/app.py`
HOME = str(UI / "views" / "student_home.py")
CONSOLE = str(UI / "views" / "officer_console.py")
RULES = str(UI / "views" / "officer_rules.py")
MINE = str(UI / "views" / "student_requests.py")

WF = {"service": "makeup_exam", "steps": [
    {"id": "s1", "action": "submit_form", "actor": "student", "inputs": ["makeup_form", "supporting_document"], "depends_on": []},
    {"id": "s2", "action": "request_approval", "actor": "hod", "inputs": [], "depends_on": ["s1"]}]}
CHECKS = [{"label": "Policy compliance", "ok": True}, {"label": "Required approvals", "ok": True},
          {"label": "Dependencies OK", "ok": True}]


class Resp:
    def __init__(self, data):
        self.data = data

    def json(self):
        return self.data


def submit(at):
    next(b for b in at.button if b.label.startswith("Submit Request")).click().run()


def fake_api(monkeypatch, routes, posts=None):
    """routes: {path-suffix: json}. First suffix that the URL ends with wins."""
    def fake_get(url, **k):
        for suffix, data in routes.items():
            if url.endswith(suffix):
                return Resp(data)
        raise AssertionError("unexpected GET " + url)

    def fake_post(url, **k):
        if posts is not None:
            posts.append((url, k.get("json"), k.get("headers")))
        for suffix, data in (routes.get("__post__") or {}).items():
            if url.endswith(suffix):
                return Resp(data)
        return Resp({"request_id": "rq_1", "status": "queued"})

    monkeypatch.setattr(httpx, "get", fake_get)
    monkeypatch.setattr(httpx, "post", fake_post)


BASE = {"/config": {"app_name": "College Services", "tagline": "t"},
        "/services": [{"id": "makeup_exam", "name": "Make-up examination", "description": "d"}]}


def test_released_workflow_is_shown_with_checklist(monkeypatch):
    fake_api(monkeypatch, {**BASE,
        "/requests/rq_1/trace": {"rounds": [{"round": 1, "violations": [{"rule": "MX-01", "step": "s2", "message": "m"}], "raw": ""},
                                            {"round": 2, "violations": [], "raw": ""}]},
        "/requests/rq_1": {"status": "released", "workflow": WF, "checks": CHECKS, "policy_version": "draft-0.1"}})
    at = AppTest.from_file(HOME, default_timeout=10).run()
    at.text_area[0].set_value("I missed my internal exam. How do I apply for a make-up exam?")
    submit(at)
    assert not at.exception
    page = " ".join(m.value for m in at.markdown)
    assert "generated and verified" in page and "HOD Approval" in page and "Required approvals" in page
    assert "Policy draft-0.1" in page


def test_no_college_branding_in_student_screen(monkeypatch):
    fake_api(monkeypatch, BASE)
    at = AppTest.from_file(HOME, default_timeout=10).run()
    page = " ".join(m.value for m in at.markdown).lower()
    assert "srit" not in page and "ananthapuramu" not in page


def test_referred_request_shows_officer_message(monkeypatch):
    fake_api(monkeypatch, {**BASE, "/requests/rq_1": {"status": "referred", "reason": "still invalid"}})
    at = AppTest.from_file(HOME, default_timeout=10).run()
    at.text_area[0].set_value("Please help me with something unusual and long enough")
    submit(at)
    assert any("officer will review" in w.value for w in at.warning)


def test_short_text_is_rejected_client_side(monkeypatch):
    fake_api(monkeypatch, BASE)
    at = AppTest.from_file(HOME, default_timeout=10).run()
    at.text_area[0].set_value("hi")
    submit(at)
    assert any("at least 10" in w.value for w in at.warning)


def test_service_chip_fills_example_text(monkeypatch):
    fake_api(monkeypatch, BASE)
    at = AppTest.from_file(HOME, default_timeout=10).run()
    next(b for b in at.button if b.label == "Make-up examination").click().run()
    assert "make-up exam" in at.text_area[0].value


def test_my_requests_lists_only_this_name(monkeypatch):
    fake_api(monkeypatch, {**BASE, "/my-requests": [{"id": "rq_1", "requester": "Student", "service": "makeup_exam",
                                                     "status": "referred", "text": "x" * 12, "created_at": "2026-12-19T10:00:00"}],
                           "/requests/rq_1": {"status": "referred", "reason": "r"}})
    at = AppTest.from_file(MINE, default_timeout=10).run()
    assert not at.exception and len(at.selectbox[0].options) == 1 and "rq_1" in at.selectbox[0].options[0]


OFFICER_ROUTES = {**BASE,
    "/stats": {"total": 4, "verified": 1, "pending": 1, "referred": 2, "resolved": 0},
    "/requests": [{"id": "rq_9", "requester": "Student A", "service": "makeup_exam", "status": "referred",
                   "text": "need help", "created_at": "2026-12-19T10:00:00"}],
    "/requests/rq_9/trace": {"request_id": "rq_9", "text": "need help", "status": "referred", "requester": "Student A",
                             "service": "makeup_exam", "created_at": "2026-12-19T10:00:00", "reason": "still invalid",
                             "rules": {"version": "draft-0.1", "rules": [{"id": "MX-01", "type": "action_before", "message": "verify first"}]},
                             "rounds": [{"round": 1, "raw": "{}", "violations": [{"rule": "MX-01", "step": "s2", "message": "verify first"}]}],
                             "audit": [{"time": "2026-12-19T10:00:00", "event": "Request submitted by Student A"}]},
    "/requests/rq_9": {"status": "referred", "reason": "still invalid"}}


def test_officer_console_shows_stats_details_and_buttons(monkeypatch):
    fake_api(monkeypatch, OFFICER_ROUTES)
    at = AppTest.from_file(CONSOLE, default_timeout=10).run()
    assert not at.exception
    page = " ".join(m.value for m in at.markdown)
    assert "Request Details — rq_9" in page and "MX-01" in page and "Student A" in page
    labels = [b.label for b in at.button]
    assert "Approve & Release" in labels and "Resolve Manually" in labels
    # both actions need a note first
    assert all(b.disabled for b in at.button if b.label in ("Approve & Release", "Resolve Manually"))


def test_officer_approve_sends_key_and_note(monkeypatch):
    posts = []
    fake_api(monkeypatch, {**OFFICER_ROUTES, "__post__": {"/approve": {"status": "officer_approved"}}}, posts)
    at = AppTest.from_file(CONSOLE, default_timeout=10).run()
    at.text_input(key="note_rq_9").set_value("Checked with HOD, fine").run()
    next(b for b in at.button if b.label == "Approve & Release").click().run()
    url, body, headers = posts[-1]
    assert url.endswith("/requests/rq_9/approve") and body["note"] == "Checked with HOD, fine"
    assert headers["X-Officer-Key"]


def test_officer_console_without_key_shows_error(monkeypatch):
    fake_api(monkeypatch, {**OFFICER_ROUTES, "/stats": {"error": {"code": "UNAUTHORIZED", "message": "officer key missing or wrong"}}})
    at = AppTest.from_file(CONSOLE, default_timeout=10).run()
    assert any("officer key" in e.value for e in at.error)


def test_rules_page_lists_rules(monkeypatch):
    fake_api(monkeypatch, {**BASE, "/services/makeup_exam/rules": {"version": "draft-0.1", "rules": [
        {"id": "MX-01", "type": "action_before", "message": "verify first"}]}})
    at = AppTest.from_file(RULES, default_timeout=10).run()
    assert not at.exception
