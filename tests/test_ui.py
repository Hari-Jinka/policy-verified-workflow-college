from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

import httpx  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "ui" / "app.py")

WF = {"service": "makeup_exam", "steps": [
    {"id": "s1", "action": "submit_form", "actor": "student", "inputs": ["makeup_form", "supporting_document"], "depends_on": []},
    {"id": "s2", "action": "request_approval", "actor": "hod", "inputs": [], "depends_on": ["s1"]}]}


class Resp:
    def __init__(self, data):
        self.data = data

    def json(self):
        return self.data


def test_released_workflow_is_shown(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: Resp({"request_id": "rq_1", "status": "queued"}))

    def fake_get(url, **k):
        if url.endswith("/trace"):
            return Resp({"rounds": [{"round": 1, "violations": [{"rule": "MX-01", "step": "s2", "message": "m"}]},
                                    {"round": 2, "violations": []}]})
        return Resp({"status": "released", "workflow": WF})

    monkeypatch.setattr(httpx, "get", fake_get)
    at = AppTest.from_file(APP, default_timeout=10).run()
    at.text_area[0].set_value("I missed my internal exam. How do I apply for a make-up exam?")
    at.button[-1].click().run()
    assert not at.exception
    assert any("Rule-verified" in s.value for s in at.success)
    assert any("Head of Department" in m.value for m in at.markdown)


def test_referred_request_shows_officer_message(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: Resp({"request_id": "rq_2", "status": "queued"}))
    monkeypatch.setattr(httpx, "get", lambda *a, **k: Resp({"status": "referred", "reason": "still invalid"}))
    at = AppTest.from_file(APP, default_timeout=10).run()
    at.text_area[0].set_value("Please help me with something unusual and long enough")
    at.button[-1].click().run()
    assert any("officer will review" in w.value for w in at.warning)


def test_short_text_is_rejected_client_side():
    at = AppTest.from_file(APP, default_timeout=10).run()
    at.text_area[0].set_value("hi")
    at.button[-1].click().run()
    assert any("at least 10" in w.value for w in at.warning)
