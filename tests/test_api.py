import json

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.routes import get_llm
from src.generator.llm_client import FakeLLM
from src.generator.samples import DRAFT, FIXED

TEXT = "I missed my internal exam because I was unwell. How do I apply for a make-up exam?"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    yield TestClient(app)
    app.dependency_overrides.clear()


def use_llm(replies):
    app.dependency_overrides[get_llm] = lambda: FakeLLM(replies)


def test_submit_then_get_released_workflow(client):
    use_llm([json.dumps(DRAFT), json.dumps(FIXED)])
    r = client.post("/api/v1/requests", json={"text": TEXT})
    assert r.status_code == 202 and r.json()["status"] == "queued"
    rid = r.json()["request_id"]
    s = client.get(f"/api/v1/requests/{rid}").json()
    assert s["status"] == "released" and s["rounds_used"] == 2
    assert [x["id"] for x in s["workflow"]["steps"]] == ["s1", "s2", "s3", "s4", "s5"]


def test_trace_shows_violations_of_round_one(client):
    use_llm([json.dumps(DRAFT), json.dumps(FIXED)])
    rid = client.post("/api/v1/requests", json={"text": TEXT}).json()["request_id"]
    t = client.get(f"/api/v1/requests/{rid}/trace").json()
    assert len(t["rounds"]) == 2
    assert {v["rule"] for v in t["rounds"][0]["violations"]} == {"MX-01", "MX-02", "MX-04"}
    assert t["rounds"][1]["violations"] == []


def test_never_valid_request_is_referred(client):
    use_llm([json.dumps(DRAFT)] * 3)
    rid = client.post("/api/v1/requests", json={"text": TEXT}).json()["request_id"]
    s = client.get(f"/api/v1/requests/{rid}").json()
    assert s["status"] == "referred" and "workflow" not in s


def test_llm_crash_ends_referred_not_released(client):
    class Broken:
        def complete(self, system, user):
            raise TimeoutError("slow")
    app.dependency_overrides[get_llm] = lambda: Broken()
    rid = client.post("/api/v1/requests", json={"text": TEXT}).json()["request_id"]
    assert client.get(f"/api/v1/requests/{rid}").json()["status"] == "referred"


def test_too_short_text_gives_validation_error(client):
    r = client.post("/api/v1/requests", json={"text": "hi"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_unknown_request_is_404_with_error_shape(client):
    r = client.get("/api/v1/requests/rq_doesnotexist")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_services_list(client):
    names = [s["id"] for s in client.get("/api/v1/services").json()]
    assert "makeup_exam" in names and len(names) == 5
