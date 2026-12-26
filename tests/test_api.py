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
    assert "makeup_exam" in names and len(names) == 6 and "lab_booking" in names


# ---------------- officer console / v0.3 ----------------
OFFICER = {"X-Officer-Key": "officer-dev"}


def make_referred(client):
    use_llm([json.dumps(DRAFT)] * 3)
    return client.post("/api/v1/requests", json={"text": TEXT, "requester": "Student A"}).json()["request_id"]


def test_released_status_has_checklist_and_policy_version(client):
    use_llm([json.dumps(DRAFT), json.dumps(FIXED)])
    rid = client.post("/api/v1/requests", json={"text": TEXT}).json()["request_id"]
    s = client.get(f"/api/v1/requests/{rid}").json()
    assert s["policy_version"] == "draft-0.1"
    assert s["checks"][0] == {"label": "Policy compliance", "ok": True}
    assert {c["label"] for c in s["checks"]} >= {"Required approvals", "Approval order", "Step order", "Required documents"}
    assert all(c["ok"] for c in s["checks"])


def test_officer_endpoints_need_the_key(client):
    for path in ("/api/v1/stats", "/api/v1/requests"):
        r = client.get(path)
        assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHORIZED"
        assert client.get(path, headers={"X-Officer-Key": "wrong"}).status_code == 401
    assert client.post("/api/v1/requests/rq_x/approve", json={"note": "ok ok"}).status_code == 401


def test_officer_key_can_be_set_by_env(client, monkeypatch):
    monkeypatch.setenv("OFFICER_KEY", "s3cret")
    assert client.get("/api/v1/stats", headers=OFFICER).status_code == 401
    assert client.get("/api/v1/stats", headers={"X-Officer-Key": "s3cret"}).status_code == 200


def test_stats_and_list_buckets(client):
    use_llm([json.dumps(DRAFT), json.dumps(FIXED)])
    client.post("/api/v1/requests", json={"text": TEXT, "requester": "Student A"})
    make_referred(client)
    st = client.get("/api/v1/stats", headers=OFFICER).json()
    assert st == {"total": 2, "verified": 1, "pending": 0, "referred": 1, "resolved": 0}
    ref = client.get("/api/v1/requests?bucket=referred", headers=OFFICER).json()
    assert len(ref) == 1 and ref[0]["status"] == "referred" and ref[0]["service"] == "makeup_exam"
    assert client.get("/api/v1/requests?bucket=nope", headers=OFFICER).status_code == 422
    assert len(client.get("/api/v1/requests?q=Student A", headers=OFFICER).json()) == 2


def test_approve_releases_last_draft_flagged_as_override(client):
    rid = make_referred(client)
    r = client.post(f"/api/v1/requests/{rid}/approve", json={"note": "checked by HOD", "officer": "Kumar"}, headers=OFFICER)
    assert r.status_code == 200
    s = r.json()
    assert s["status"] == "officer_approved" and s["override"] is True and "workflow" in s
    assert s["decision"]["by"] == "Kumar"
    # the draft really broke rules, and the checklist must say so
    assert s["checks"][0]["ok"] is False
    assert client.get("/api/v1/stats", headers=OFFICER).json()["verified"] == 1


def test_resolve_releases_nothing(client):
    rid = make_referred(client)
    s = client.post(f"/api/v1/requests/{rid}/resolve", json={"note": "handled in person"}, headers=OFFICER).json()
    assert s["status"] == "resolved" and "workflow" not in s


def test_cannot_decide_twice_or_on_non_referred(client):
    rid = make_referred(client)
    body = {"note": "first decision"}
    assert client.post(f"/api/v1/requests/{rid}/resolve", json=body, headers=OFFICER).status_code == 200
    again = client.post(f"/api/v1/requests/{rid}/approve", json=body, headers=OFFICER)
    assert again.status_code == 409 and again.json()["error"]["code"] == "CONFLICT"
    use_llm([json.dumps(DRAFT), json.dumps(FIXED)])
    ok = client.post("/api/v1/requests", json={"text": TEXT}).json()["request_id"]
    assert client.post(f"/api/v1/requests/{ok}/approve", json=body, headers=OFFICER).status_code == 409


def test_approve_without_any_draft_is_refused(client):
    class Broken:
        def complete(self, system, user):
            raise TimeoutError("slow")
    app.dependency_overrides[get_llm] = lambda: Broken()
    rid = client.post("/api/v1/requests", json={"text": TEXT}).json()["request_id"]
    r = client.post(f"/api/v1/requests/{rid}/approve", json={"note": "just do it"}, headers=OFFICER)
    assert r.status_code == 409
    assert client.post(f"/api/v1/requests/{rid}/resolve", json={"note": "by phone"}, headers=OFFICER).status_code == 200


def test_note_is_required(client):
    rid = make_referred(client)
    assert client.post(f"/api/v1/requests/{rid}/approve", json={"note": ""}, headers=OFFICER).status_code == 422


def test_my_requests_filters_by_name(client):
    use_llm([json.dumps(DRAFT), json.dumps(FIXED)] * 2)
    client.post("/api/v1/requests", json={"text": TEXT, "requester": "Student A"})
    client.post("/api/v1/requests", json={"text": TEXT, "requester": "Student B"})
    mine = client.get("/api/v1/my-requests?requester=Student A").json()
    assert len(mine) == 1 and mine[0]["requester"] == "Student A"


def test_trace_has_rules_and_audit(client):
    rid = make_referred(client)
    client.post(f"/api/v1/requests/{rid}/resolve", json={"note": "handled"}, headers=OFFICER)
    t = client.get(f"/api/v1/requests/{rid}/trace").json()
    assert t["rules"]["version"] == "draft-0.1" and {r["id"] for r in t["rules"]["rules"]} >= {"MX-01", "MX-04"}
    events = [a["event"] for a in t["audit"]]
    assert events[0].startswith("Request submitted by Student A") and "resolved" in events[-1]


def test_config_and_rules_endpoints(client, monkeypatch):
    monkeypatch.setenv("APP_NAME", "Demo College")
    assert client.get("/api/v1/config").json()["app_name"] == "Demo College"
    assert client.get("/api/v1/services/makeup_exam/rules").json()["version"] == "draft-0.1"
    assert client.get("/api/v1/services/bonafide/rules").status_code == 404


def test_old_database_is_migrated(tmp_path, monkeypatch):
    import sqlite3
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.executescript("CREATE TABLE requests (id TEXT PRIMARY KEY, text TEXT NOT NULL, service TEXT, status TEXT NOT NULL, "
                      "rounds_used INTEGER DEFAULT 0, workflow TEXT, reason TEXT, created_at TEXT NOT NULL, finished_at TEXT);"
                      "INSERT INTO requests(id,text,status,created_at) VALUES ('rq_old','t','released','2026-01-01T00:00:00');")
    con.commit()
    con.close()
    monkeypatch.setenv("DB_PATH", str(path))
    from src.storage import db
    assert db.get_request("rq_old")["decision"] is None
    assert db.stats()["total"] == 1


def test_lab_booking_end_to_end(client):
    from tests.test_verifier import LAB_GOOD
    use_llm([json.dumps(LAB_GOOD)])
    rid = client.post("/api/v1/requests", json={"text": "I am faculty and need the computer lab on Friday 10 to 1 for a practical"}).json()["request_id"]
    s = client.get(f"/api/v1/requests/{rid}").json()
    assert s["status"] == "released" and s["service"] == "lab_booking" and s["rounds_used"] == 1
    assert "Responsible roles" in [c["label"] for c in s["checks"]] and all(c["ok"] for c in s["checks"])
