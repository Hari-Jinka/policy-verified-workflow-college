import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.routes import get_llm
from src.generator.llm_client import FakeLLM
from src.generator.samples import DRAFT, FIXED
from src.storage import db, flow, policies, users

TEXT = "I missed my internal exam because I was unwell. How do I apply for a make-up exam?"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
PDF = b"%PDF-1.4\n" + b"0" * 64
API = "/api/v1"


@pytest.fixture
def client():
    policies.sync_from_yaml()
    yield TestClient(app)
    app.dependency_overrides.clear()


def as_user(client, role, name=None):
    """Create (once per test client) and log in a user with the given role; returns auth headers."""
    username = f"{role}_{name or 'one'}"
    tokens = client.__dict__.setdefault("_tokens", {})
    if username not in tokens:
        users.create_user(username, name or role.title(), role, "password123")
        tokens[username] = client.post(f"{API}/auth/login", json={"username": username, "password": "password123"}).json()["token"]
    return {"Authorization": f"Bearer {tokens[username]}"}


def use_llm(replies):
    app.dependency_overrides[get_llm] = lambda: FakeLLM(replies)


def submit(client, headers, text=TEXT):
    return client.post(f"{API}/requests", json={"text": text}, headers=headers).json()["request_id"]


def released(client):
    use_llm([json.dumps(DRAFT), json.dumps(FIXED)])
    h = as_user(client, "student")
    return submit(client, h), h


def referred(client, who="student"):
    use_llm([json.dumps(DRAFT)] * 3)
    return submit(client, as_user(client, who))


# ---------------- login and roles ----------------
def test_submit_needs_login(client):
    assert client.post(f"{API}/requests", json={"text": TEXT}).status_code == 401


def test_staff_cannot_submit_requests(client):
    r = client.post(f"{API}/requests", json={"text": TEXT}, headers=as_user(client, "hod"))
    assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"


def test_register_login_me_logout(client):
    r = client.post(f"{API}/auth/register", json={"username": "Asha01", "name": "Asha", "password": "longpassword1"})
    assert r.status_code == 201 and r.json()["role"] == "student"
    assert client.post(f"{API}/auth/register", json={"username": "asha01", "name": "X Y", "password": "longpassword1"}).status_code == 409
    tok = client.post(f"{API}/auth/login", json={"username": "ASHA01", "password": "longpassword1"}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert client.get(f"{API}/auth/me", headers=h).json()["name"] == "Asha"
    client.post(f"{API}/auth/logout", headers=h)
    assert client.get(f"{API}/auth/me", headers=h).status_code == 401


def test_wrong_password_and_throttle(client):
    users.create_user("kiran", "Kiran", "student", "rightpassword1")
    for _ in range(5):
        assert client.post(f"{API}/auth/login", json={"username": "kiran", "password": "bad"}).status_code == 401
    r = client.post(f"{API}/auth/login", json={"username": "kiran", "password": "rightpassword1"})
    assert r.status_code == 429


def test_short_password_rejected(client):
    r = client.post(f"{API}/auth/register", json={"username": "abc", "name": "Abc", "password": "short"})
    assert r.status_code == 422


def test_passwords_and_tokens_are_not_stored_in_clear(client):
    h = as_user(client, "student")
    with db.connect() as c:
        from sqlalchemy import text
        pw = c.execute(text("SELECT password_hash FROM users")).scalar()
        th = c.execute(text("SELECT token_hash FROM sessions")).scalar()
    assert pw.startswith("scrypt$") and "password123" not in pw
    assert h["Authorization"].split()[1] not in th


# ---------------- requests ----------------
def test_released_status_has_checklist_policy_version_and_tasks(client):
    rid, h = released(client)
    s = client.get(f"{API}/requests/{rid}", headers=h).json()
    assert s["status"] == "released" and s["rounds_used"] == 2 and s["stage"] == "in_progress"
    assert s["policy_version"] == "v1"
    assert [x["id"] for x in s["workflow"]["steps"]] == ["s1", "s2", "s3", "s4", "s5"]
    assert s["checks"][0] == {"label": "Policy compliance", "ok": True} and all(c["ok"] for c in s["checks"])
    assert [t["status"] for t in s["tasks"]] == ["ready", "waiting", "waiting", "waiting", "waiting"]
    assert any("Workflow started" in e["event"] for e in s["events"])


def test_other_students_request_looks_missing(client):
    rid, _ = released(client)
    other = as_user(client, "student", "two")
    assert client.get(f"{API}/requests/{rid}", headers=other).status_code == 404
    assert client.get(f"{API}/requests/{rid}/trace", headers=other).status_code == 404
    assert client.get(f"{API}/requests/{rid}", headers=as_user(client, "hod")).status_code == 200


def test_trace_hides_raw_model_output_from_students(client):
    rid, h = released(client)
    assert client.get(f"{API}/requests/{rid}/trace", headers=h).json()["rounds"][0]["raw"] is None
    t = client.get(f"{API}/requests/{rid}/trace", headers=as_user(client, "office")).json()
    assert t["rounds"][0]["raw"] and {v["rule"] for v in t["rounds"][0]["violations"]} == {"MX-01", "MX-02", "MX-04"}
    assert t["rounds"][1]["violations"] == []


def test_never_valid_request_is_referred_and_has_no_tasks(client):
    rid = referred(client)
    s = client.get(f"{API}/requests/{rid}", headers=as_user(client, "student")).json()
    assert s["status"] == "referred" and "workflow" not in s and "tasks" not in s


def test_llm_crash_ends_referred_not_released(client):
    class Broken:
        def complete(self, system, user):
            raise TimeoutError("slow")
    app.dependency_overrides[get_llm] = lambda: Broken()
    h = as_user(client, "student")
    rid = submit(client, h)
    assert client.get(f"{API}/requests/{rid}", headers=h).json()["status"] == "referred"


def test_validation_and_404_error_shapes(client):
    h = as_user(client, "student")
    r = client.post(f"{API}/requests", json={"text": "hi"}, headers=h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"
    r = client.get(f"{API}/requests/rq_doesnotexist", headers=h)
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_services_list(client):
    names = [s["id"] for s in client.get(f"{API}/services").json()]
    assert "makeup_exam" in names and len(names) == 7 and "lab_booking" in names and "research_access" in names


def test_my_requests_only_shows_own(client):
    use_llm([json.dumps(DRAFT), json.dumps(FIXED)] * 2)
    a, b = as_user(client, "student", "a"), as_user(client, "student", "b")
    submit(client, a)
    submit(client, b)
    mine = client.get(f"{API}/my-requests", headers=a).json()
    assert len(mine) == 1 and mine[0]["requester"] == "a"


def test_lab_booking_end_to_end(client):
    from tests.test_verifier import LAB_GOOD
    use_llm([json.dumps(LAB_GOOD)])
    h = as_user(client, "faculty")
    rid = submit(client, h, "I am faculty and need the computer lab on Friday 10 to 1 for a practical")
    s = client.get(f"{API}/requests/{rid}", headers=h).json()
    assert s["status"] == "released" and s["service"] == "lab_booking" and s["rounds_used"] == 1
    assert "Responsible roles" in [c["label"] for c in s["checks"]] and all(c["ok"] for c in s["checks"])


def test_research_access_end_to_end_with_tracking(client):
    from src.generator.samples import RESEARCH_OK
    use_llm([json.dumps(RESEARCH_OK)])
    h = as_user(client, "student", "r")
    rid = submit(client, h, "I need the computing lab for my final year project for two months, my mentor recommends it")
    s = client.get(f"{API}/requests/{rid}", headers=h).json()
    assert s["status"] == "released" and s["service"] == "research_access" and s["rounds_used"] == 1
    assert [t["action"] for t in s["tasks"]][-2:] == ["complete_induction", "submit_completion_report"]
    # the applicant uploads both documents and submits; the in-charge then reviews, approves, gives the induction
    for label in ("access_application_form", "recommendation_letter"):
        r = client.post(f"{API}/requests/{rid}/documents", data={"label": label}, files={"file": ("a.pdf", PDF, "application/pdf")}, headers=h)
        assert r.status_code == 201, r.text
    first = s["tasks"][0]["id"]
    assert client.post(f"{API}/tasks/{first}/submit", headers=h).status_code == 200
    lab = as_user(client, "lab_incharge")
    for _ in range(3):  # technical review, allocation approval, induction (the system notice completes itself)
        inbox = client.get(f"{API}/inbox", headers=lab).json()
        assert len(inbox) == 1 and inbox[0]["request_id"] == rid
        assert client.post(f"{API}/tasks/{inbox[0]['id']}/decide", json={"decision": "approve", "note": ""}, headers=lab).status_code == 200
    s = client.get(f"{API}/requests/{rid}", headers=h).json()
    assert s["stage"] == "in_progress" and s["tasks"][-1]["status"] == "ready"  # waiting for the applicant's completion report


def test_policy_files_update_database_only_when_nobody_edited_them(client, tmp_path, monkeypatch):
    import yaml
    rules = tmp_path / "rules"
    rules.mkdir()
    monkeypatch.setattr(policies, "ROOT", tmp_path)

    def write(version, msg):
        (rules / "demo.yaml").write_text(yaml.safe_dump({"service": "demo", "version": version, "rules": [
            {"id": "D-01", "type": "required_approvals", "approvers": ["hod"], "message": msg}]}))
    write("1.0", "first")
    assert policies.sync_from_yaml() == ["demo"]
    assert policies.sync_from_yaml() == []  # nothing changed
    write("2.0", "second")
    assert policies.sync_from_yaml() == ["demo"]
    a = policies.active("demo")
    assert a["version"] == 2 and a["label"] == "2.0" and a["rules"][0]["message"] == "second"
    policies.publish("demo", [{"id": "D-01", "type": "required_approvals", "approvers": ["dean"], "message": "admin edit"}], "mine", "admin")
    write("3.0", "third")
    assert policies.sync_from_yaml() == []  # an administrator's version is never overwritten by a file
    assert policies.active("demo")["rules"][0]["message"] == "admin edit"


# ---------------- officer console ----------------
def test_officer_endpoints_need_the_right_role(client):
    for path in ("/stats", "/requests"):
        assert client.get(API + path).status_code == 401
        assert client.get(API + path, headers=as_user(client, "student")).status_code == 403
        assert client.get(API + path, headers=as_user(client, "hod")).status_code == 403
        assert client.get(API + path, headers=as_user(client, "office")).status_code == 200
        assert client.get(API + path, headers=as_user(client, "admin")).status_code == 200


def test_stats_and_list_buckets(client):
    released(client)
    referred(client, "student")
    office = as_user(client, "office")
    st = client.get(f"{API}/stats", headers=office).json()
    assert st == {"total": 2, "verified": 1, "pending": 0, "referred": 1, "resolved": 0}
    ref = client.get(f"{API}/requests?bucket=referred", headers=office).json()
    assert len(ref) == 1 and ref[0]["status"] == "referred" and ref[0]["service"] == "makeup_exam"
    assert client.get(f"{API}/requests?bucket=nope", headers=office).status_code == 422
    assert len(client.get(f"{API}/requests?q=student", headers=office).json()) == 2


def test_approve_releases_last_draft_flagged_and_starts_tracking(client):
    rid = referred(client)
    office = as_user(client, "office", "kumar")
    r = client.post(f"{API}/requests/{rid}/approve", json={"note": "checked by HOD"}, headers=office)
    assert r.status_code == 200
    s = r.json()
    assert s["status"] == "officer_approved" and s["override"] is True and s["decision"]["by"] == "kumar"
    assert s["checks"][0]["ok"] is False  # the draft really broke rules and the checklist says so
    assert s["tasks"] and s["stage"] == "in_progress"
    assert client.get(f"{API}/stats", headers=office).json()["verified"] == 1


def test_resolve_releases_nothing(client):
    rid = referred(client)
    s = client.post(f"{API}/requests/{rid}/resolve", json={"note": "handled in person"}, headers=as_user(client, "office")).json()
    assert s["status"] == "resolved" and "workflow" not in s


def test_cannot_decide_twice_or_on_released(client):
    rid = referred(client)
    office = as_user(client, "office")
    body = {"note": "first decision"}
    assert client.post(f"{API}/requests/{rid}/resolve", json=body, headers=office).status_code == 200
    again = client.post(f"{API}/requests/{rid}/approve", json=body, headers=office)
    assert again.status_code == 409 and again.json()["error"]["code"] == "CONFLICT"
    ok, _ = released(client)
    assert client.post(f"{API}/requests/{ok}/approve", json=body, headers=office).status_code == 409


def test_approve_without_any_draft_is_refused(client):
    class Broken:
        def complete(self, system, user):
            raise TimeoutError("slow")
    app.dependency_overrides[get_llm] = lambda: Broken()
    rid = submit(client, as_user(client, "student"))
    office = as_user(client, "office")
    assert client.post(f"{API}/requests/{rid}/approve", json={"note": "just do it"}, headers=office).status_code == 409
    assert client.post(f"{API}/requests/{rid}/resolve", json={"note": "by phone"}, headers=office).status_code == 200


def test_note_is_required(client):
    rid = referred(client)
    assert client.post(f"{API}/requests/{rid}/approve", json={"note": ""}, headers=as_user(client, "office")).status_code == 422


def test_trace_audit_and_rules(client):
    rid = referred(client)
    office = as_user(client, "office")
    client.post(f"{API}/requests/{rid}/resolve", json={"note": "handled"}, headers=office)
    t = client.get(f"{API}/requests/{rid}/trace", headers=office).json()
    assert t["rules"]["version"] == "v1" and {r["id"] for r in t["rules"]["rules"]} >= {"MX-01", "MX-04"}
    events = [a["event"] for a in t["audit"]]
    assert "Request submitted" in events[0] and "resolved" in events[-1]


def test_config_policies_and_rules_endpoints(client, monkeypatch):
    monkeypatch.setenv("APP_NAME", "Demo College")
    assert client.get(f"{API}/config").json()["app_name"] == "Demo College"
    pols = {p["service"]: p for p in client.get(f"{API}/policies").json()}
    assert pols["makeup_exam"]["has_rules"] and pols["makeup_exam"]["version"] == "v1"
    assert not pols["bonafide"]["has_rules"] and pols["bonafide"]["rules"] == []
    assert client.get(f"{API}/services/makeup_exam/rules").json()["version"] == "v1"
    assert client.get(f"{API}/services/bonafide/rules").status_code == 404


def test_old_database_is_migrated(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.executescript("CREATE TABLE requests (id TEXT PRIMARY KEY, text TEXT NOT NULL, service TEXT, status TEXT NOT NULL, "
                      "rounds_used INTEGER DEFAULT 0, workflow TEXT, reason TEXT, created_at TEXT NOT NULL, finished_at TEXT);"
                      "INSERT INTO requests(id,text,status,created_at) VALUES ('rq_old','t','released','2026-01-01T00:00:00');")
    con.commit()
    con.close()
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_PATH", str(path))
    assert db.get_request("rq_old")["decision"] is None
    assert db.stats()["total"] == 1


# ---------------- step tracking and uploads ----------------
def upload(client, h, rid, label, data=PNG, name="scan.png"):
    return client.post(f"{API}/requests/{rid}/documents", data={"label": label}, files={"file": (name, data)}, headers=h)


def finish_student_step(client, h, rid):
    assert upload(client, h, rid, "makeup_form", PDF, "form.pdf").status_code == 201
    assert upload(client, h, rid, "supporting_document", PNG, "medical.png").status_code == 201
    task = client.get(f"{API}/requests/{rid}", headers=h).json()["tasks"][0]
    r = client.post(f"{API}/tasks/{task['id']}/submit", headers=h)
    assert r.status_code == 200, r.text


def task_for(client, rid, step):
    s = client.get(f"{API}/requests/{rid}", headers=as_user(client, "office")).json()
    return next(t for t in s["tasks"] if t["step_id"] == step)


def test_full_lifecycle_to_completed(client):
    rid, h = released(client)
    finish_student_step(client, h, rid)
    # office is next; advisor and hod are not allowed yet
    assert [t["request_id"] for t in client.get(f"{API}/inbox", headers=as_user(client, "office")).json()] == [rid]
    assert client.get(f"{API}/inbox", headers=as_user(client, "class_advisor")).json() == []
    for role, step in (("office", "s2"), ("class_advisor", "s3"), ("hod", "s4")):
        t = task_for(client, rid, step)
        assert t["status"] == "ready"
        r = client.post(f"{API}/tasks/{t['id']}/decide", json={"decision": "approve", "note": "ok"}, headers=as_user(client, role))
        assert r.status_code == 200, r.text
    s = client.get(f"{API}/requests/{rid}", headers=h).json()
    assert s["stage"] == "completed" and all(t["status"] == "done" for t in s["tasks"])
    assert s["tasks"][-1]["done_by"] == "system"  # the notify step ran by itself
    assert any("Request completed" in e["event"] for e in s["events"])


def test_rejection_stops_the_request(client):
    rid, h = released(client)
    finish_student_step(client, h, rid)
    t = task_for(client, rid, "s2")
    office = as_user(client, "office")
    assert client.post(f"{API}/tasks/{t['id']}/decide", json={"decision": "reject", "note": ""}, headers=office).status_code == 422
    assert client.post(f"{API}/tasks/{t['id']}/decide", json={"decision": "reject", "note": "photo is blurred"}, headers=office).status_code == 200
    s = client.get(f"{API}/requests/{rid}", headers=h).json()
    assert s["stage"] == "rejected" and [t["status"] for t in s["tasks"]][1:] == ["rejected", "cancelled", "cancelled", "cancelled"]
    assert s["tasks"][1]["note"] == "photo is blurred"
    assert client.get(f"{API}/inbox", headers=as_user(client, "class_advisor")).json() == []


def test_only_the_assigned_role_can_decide_and_only_once(client):
    rid, h = released(client)
    finish_student_step(client, h, rid)
    t = task_for(client, rid, "s2")
    body = {"decision": "approve", "note": ""}
    assert client.post(f"{API}/tasks/{t['id']}/decide", json=body, headers=as_user(client, "hod")).status_code == 404
    assert client.post(f"{API}/tasks/{t['id']}/decide", json=body, headers=h).status_code == 403
    assert client.post(f"{API}/tasks/{t['id']}/decide", json=body, headers=as_user(client, "office")).status_code == 200
    assert client.post(f"{API}/tasks/{t['id']}/decide", json=body, headers=as_user(client, "office")).status_code == 409


def test_step_cannot_be_decided_before_its_turn(client):
    rid, h = released(client)
    t = task_for(client, rid, "s4")  # hod step, still waiting
    r = client.post(f"{API}/tasks/{t['id']}/decide", json={"decision": "approve", "note": ""}, headers=as_user(client, "hod"))
    assert r.status_code == 409


def test_submit_needs_every_required_file(client):
    rid, h = released(client)
    upload(client, h, rid, "makeup_form", PDF, "form.pdf")
    task = client.get(f"{API}/requests/{rid}", headers=h).json()["tasks"][0]
    r = client.post(f"{API}/tasks/{task['id']}/submit", headers=h)
    assert r.status_code == 409 and "supporting_document" in r.json()["error"]["message"]


def test_upload_checks(client, monkeypatch):
    rid, h = released(client)
    assert upload(client, h, rid, "nonsense", PDF, "a.pdf").status_code == 422          # not a required input
    assert upload(client, h, rid, "makeup_form", b"<script>", "a.html").status_code == 422  # type not allowed
    assert upload(client, h, rid, "makeup_form", b"not really a pdf", "a.pdf").status_code == 422  # content mismatch
    monkeypatch.setattr("src.api.flow_routes.MAX_MB", 0)
    assert upload(client, h, rid, "makeup_form", PDF, "a.pdf").status_code == 413
    monkeypatch.setattr("src.api.flow_routes.MAX_MB", 5)
    assert upload(client, h, rid, "makeup_form", PDF, "../../etc/passwd.pdf").json()["filename"] == "passwd.pdf"


def test_others_cannot_upload_and_files_frozen_after_submit(client):
    rid, h = released(client)
    assert upload(client, as_user(client, "student", "two"), rid, "makeup_form", PDF, "a.pdf").status_code == 404
    assert upload(client, as_user(client, "hod"), rid, "makeup_form", PDF, "a.pdf").status_code == 403
    finish_student_step(client, h, rid)
    assert upload(client, h, rid, "makeup_form", PDF, "late.pdf").status_code == 409


def test_document_download_permissions(client):
    rid, h = released(client)
    doc = upload(client, h, rid, "makeup_form", PDF, "form.pdf").json()
    url = f"{API}/documents/{doc['id']}/download"
    ok = client.get(url, headers=h)
    assert ok.status_code == 200 and ok.content == PDF and "attachment" in ok.headers["content-disposition"]
    assert client.get(url, headers=as_user(client, "office")).status_code == 200
    assert client.get(url, headers=as_user(client, "student", "two")).status_code == 404
    assert client.get(url).status_code == 401


def test_stored_file_name_never_uses_the_uploaded_name(client):
    rid, h = released(client)
    upload(client, h, rid, "makeup_form", PDF, "evil name.pdf")
    stored = flow.list_documents(rid)[0]
    assert "evil" not in flow.get_document(stored["id"])["stored_path"]


# ---------------- policies, versions, announcements ----------------
MAKEUP_PLUS_DEAN = None


def makeup_rules_with_dean():
    from src.verifier.engine import load_yaml, ROOT
    rules = load_yaml(ROOT / "rules" / "makeup_exam.yaml")["rules"]
    rules = [r for r in rules if r["id"] != "MX-02"]
    rules.append({"id": "MX-02", "type": "required_approvals", "approvers": ["class_advisor", "hod", "dean"],
                  "message": "approval from class_advisor, hod and dean is required"})
    return rules


def test_new_policy_version_changes_the_verdict_and_rollback_restores_it(client):
    admin = as_user(client, "admin")
    pub = client.post(f"{API}/admin/policies", headers=admin, json={
        "service": "makeup_exam", "rules": makeup_rules_with_dean(), "note": "Dean must now approve make-up exams"})
    assert pub.status_code == 201 and pub.json()["version"] == 2
    use_llm([json.dumps(FIXED)] * 3)  # worked under v1, lacks the dean under v2
    h = as_user(client, "student")
    assert client.get(f"{API}/requests/{submit(client, h)}", headers=h).json()["status"] == "referred"
    hist = client.get(f"{API}/admin/policies/makeup_exam", headers=admin).json()
    assert [(p["version"], p["status"]) for p in hist] == [(2, "active"), (1, "archived")]
    assert client.post(f"{API}/admin/policies/{hist[1]['id']}/activate", headers=admin).status_code == 200
    use_llm([json.dumps(FIXED)])
    assert client.get(f"{API}/requests/{submit(client, h)}", headers=h).json()["status"] == "released"


def test_request_keeps_the_version_that_verified_it(client):
    rid, h = released(client)
    client.post(f"{API}/admin/policies", headers=as_user(client, "admin"),
                json={"service": "makeup_exam", "rules": makeup_rules_with_dean(), "note": "n"})
    s = client.get(f"{API}/requests/{rid}", headers=h).json()
    assert s["policy_version"] == "v1" and s["checks"][0]["ok"] is True


def test_invalid_rules_are_rejected_with_reasons(client):
    admin = as_user(client, "admin")
    def publish(rules, service="makeup_exam"):
        return client.post(f"{API}/admin/policies", headers=admin, json={"service": service, "rules": rules, "note": ""})
    assert publish([]).status_code == 422
    bad = publish([{"id": "X1", "type": "mystery", "message": "m"}])
    assert bad.status_code == 422 and "unknown type" in bad.json()["error"]["message"]
    bad = publish([{"id": "X1", "type": "action_actor", "action": "fly", "actor": "hod", "message": "m"}])
    assert "unknown action 'fly'" in bad.json()["error"]["message"]
    bad = publish([{"id": "X1", "type": "required_approvals", "approvers": ["wizard"], "message": "m"}])
    assert "unknown actor 'wizard'" in bad.json()["error"]["message"]
    assert publish(makeup_rules_with_dean(), service="nope").status_code == 422
    # nothing was published by the failed attempts
    assert len(client.get(f"{API}/admin/policies/makeup_exam", headers=admin).json()) == 1


def test_only_admin_can_manage_policies_notices_and_users(client):
    calls = [("post", "/admin/policies", {"service": "makeup_exam", "rules": makeup_rules_with_dean()}),
             ("post", "/admin/announcements", {"title": "Hello there"}), ("get", "/admin/users", None),
             ("get", "/admin/policies/makeup_exam", None)]
    for role in ("student", "office", "hod"):
        for m, path, body in calls:
            r = getattr(client, m)(API + path, headers=as_user(client, role), **({"json": body} if body else {}))
            assert r.status_code == 403, (role, path)


def test_policy_change_and_notice_show_up_in_whats_new(client):
    admin = as_user(client, "admin")
    client.post(f"{API}/admin/policies", headers=admin, json={"service": "makeup_exam", "rules": makeup_rules_with_dean(), "note": "Dean added"})
    client.post(f"{API}/admin/announcements", headers=admin, json={"title": "Exam week notice", "body": "Offices close at 4 pm"})
    items = client.get(f"{API}/announcements").json()
    assert [i["kind"] for i in items[:2]] == ["notice", "policy"] and "version 2" in items[1]["title"]
    pols = {p["service"]: p for p in client.get(f"{API}/policies").json()}
    assert pols["makeup_exam"]["version"] == "v2" and pols["makeup_exam"]["note"] == "Dean added"


def test_admin_user_management(client):
    admin = as_user(client, "admin")
    r = client.post(f"{API}/admin/users", headers=admin, json={"username": "dr.rao", "name": "Dr Rao", "password": "password123", "role": "hod"})
    assert r.status_code == 201 and r.json()["role"] == "hod"
    assert client.post(f"{API}/admin/users", headers=admin, json={"username": "dr.rao", "name": "Dr Rao", "password": "password123", "role": "hod"}).status_code == 409
    assert client.post(f"{API}/admin/users", headers=admin, json={"username": "x.y.z", "name": "Xyz", "password": "password123", "role": "emperor"}).status_code == 422
    uid = r.json()["id"]
    tok = client.post(f"{API}/auth/login", json={"username": "dr.rao", "password": "password123"}).json()["token"]
    client.post(f"{API}/admin/users/{uid}/active", headers=admin, json={"active": False})
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401
    assert client.post(f"{API}/auth/login", json={"username": "dr.rao", "password": "password123"}).status_code == 401


def test_bootstrap_admin_only_when_no_users(client, monkeypatch):
    assert users.bootstrap_admin() is not None
    assert users.bootstrap_admin() is None


# ---------------- deleting ----------------
def test_requester_can_delete_own_request_with_its_files_and_others_cannot(client, tmp_path):
    rid, h = released(client)
    up = upload(client, h, rid, "makeup_form", PDF, "form.pdf")
    stored = db_stored_path(up.json()["id"])
    assert stored and __import__("pathlib").Path(stored).exists()
    # someone else, and staff who are not admin, cannot
    assert client.delete(f"{API}/requests/{rid}", headers=as_user(client, "student", "two")).status_code == 404
    assert client.delete(f"{API}/requests/{rid}", headers=as_user(client, "hod")).status_code == 403
    assert client.get(f"{API}/requests/{rid}", headers=h).status_code == 200
    # the owner can
    r = client.delete(f"{API}/requests/{rid}", headers=h)
    assert r.status_code == 200 and r.json()["deleted"] == rid
    assert client.get(f"{API}/requests/{rid}", headers=h).status_code == 404
    assert not __import__("pathlib").Path(stored).exists()
    assert db.get_rounds(rid) == [] and db.get_events(rid) == [] and flow.get_tasks(rid) == [] and flow.list_documents(rid) == []
    assert client.get(f"{API}/my-requests", headers=h).json() == []


def db_stored_path(doc_id):
    d = flow.get_document(doc_id)
    return d["stored_path"] if d else None


def test_admin_can_delete_any_request_but_not_one_being_checked(client):
    rid, h = released(client)
    admin = as_user(client, "admin")
    db.set_status(rid, "running")
    r = client.delete(f"{API}/requests/{rid}", headers=h)
    assert r.status_code == 409
    assert client.delete(f"{API}/requests/{rid}", headers=admin).status_code == 409
    db.set_status(rid, "released")
    assert client.delete(f"{API}/requests/{rid}", headers=admin).status_code == 200
    assert client.delete(f"{API}/requests/{rid}", headers=admin).status_code == 404


def test_delete_requires_login(client):
    rid, _ = released(client)
    assert client.delete(f"{API}/requests/{rid}").status_code == 401


def test_admin_can_delete_a_person_with_safeguards(client):
    admin = as_user(client, "admin")
    me = client.get(f"{API}/auth/me", headers=admin).json()
    # not yourself, and never the last active admin
    assert client.delete(f"{API}/admin/users/{me['id']}", headers=admin).status_code == 409
    other_admin = users.create_user("admin2", "Second Admin", "admin", "password123")
    assert client.delete(f"{API}/admin/users/{other_admin['id']}", headers=admin).status_code == 200  # two admins: fine
    # only admins may delete people
    hod = users.create_user("dr.rao", "Dr Rao", "hod", "password123")
    assert client.delete(f"{API}/admin/users/{hod['id']}", headers=as_user(client, "student")).status_code == 403
    tok = client.post(f"{API}/auth/login", json={"username": "dr.rao", "password": "password123"}).json()["token"]
    r = client.delete(f"{API}/admin/users/{hod['id']}", headers=admin)
    assert r.status_code == 200 and r.json()["deleted"] == "dr.rao"
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401  # session gone
    assert client.post(f"{API}/auth/login", json={"username": "dr.rao", "password": "password123"}).status_code == 401
    assert client.delete(f"{API}/admin/users/{hod['id']}", headers=admin).status_code == 404
    assert "dr.rao" not in [u["username"] for u in client.get(f"{API}/admin/users", headers=admin).json()]


def test_deleting_a_person_keeps_or_removes_their_requests_as_asked(client):
    admin = as_user(client, "admin")
    rid, h = released(client)
    uid = client.get(f"{API}/auth/me", headers=h).json()["id"]
    r = client.delete(f"{API}/admin/users/{uid}", headers=admin)
    assert r.status_code == 200 and r.json()["requests_deleted"] == 0
    assert db.get_request(rid) is not None  # kept for the record
    assert db.get_request(rid)["user_id"] is None  # and not handed to whoever gets the same id next
    uid2 = users.create_user("temp.s", "Temp", "student", "password123")["id"]
    tok = client.post(f"{API}/auth/login", json={"username": "temp.s", "password": "password123"}).json()["token"]
    use_llm([json.dumps(DRAFT)] * 3)
    mine = client.post(f"{API}/requests", json={"text": TEXT}, headers={"Authorization": f"Bearer {tok}"}).json()["request_id"]
    r = client.delete(f"{API}/admin/users/{uid2}?delete_requests=true", headers=admin)
    assert r.status_code == 200 and r.json()["requests_deleted"] == 1
    assert db.get_request(mine) is None
