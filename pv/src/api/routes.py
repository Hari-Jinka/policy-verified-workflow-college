import json
import os

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from src.api.deps import current_user, is_staff, require_roles
from src.api.schemas import DecisionIn, RequestIn
from src.generator.llm_client import make_client_from_env
from src.loop.orchestrator import run
from src.storage import db, flow, labs, notify, policies, users
from src.verifier.engine import ROOT, check_rule, check_structure, load_catalogue, load_rules, load_yaml, set_rules_provider
from src.verifier.models import Workflow

router = APIRouter(prefix="/api/v1")

# The verifier reads the ACTIVE policy version from the database; YAML files are only the fallback/seed.
set_rules_provider(policies.active_rules)

# What each rule type means to a student/officer (shown as a checklist).
CHECK_LABEL = {
    "required_approvals": "Required approvals",
    "approval_order": "Approval order",
    "action_before": "Step order",
    "required_inputs": "Required documents",
    "action_actor": "Responsible roles",
}


def get_llm():
    return make_client_from_env()


def _services():
    return load_yaml(ROOT / "catalogue" / "services.yaml")["services"]


def rules_info(service, version=None):
    """Rules + version for a service (the version that verified a request, else the active one), or None."""
    if not service:
        return None
    p = policies.get_version(service, version) if version else None
    p = p or policies.active(service)
    if p:
        return {"service": service, "version": f"v{p['version']}", "label": p["label"], "updated_at": p["created_at"],
                "updated_by": p["created_by"], "note": p["note"],
                "rules": [{"id": r["id"], "type": r["type"], "message": r["message"]} for r in p["rules"]]}
    try:
        data = load_yaml(ROOT / "rules" / f"{service}.yaml")
    except FileNotFoundError:
        return None
    return {"service": service, "version": str(data.get("version", "")), "label": None, "updated_at": None,
            "updated_by": None, "note": None,
            "rules": [{"id": r["id"], "type": r["type"], "message": r["message"]} for r in data["rules"]]}


def checks_for(wf, version=None):
    """Re-run the deterministic checks on a workflow and group them into a readable checklist."""
    model = Workflow(**wf)
    structure_ok = not check_structure(model, load_catalogue())
    p = policies.get_version(model.service, version) if version else None
    try:
        rules = p["rules"] if p else load_rules(model.service)
    except FileNotFoundError:
        rules = []
    groups = {}
    for rule in rules:
        label = CHECK_LABEL.get(rule["type"], rule["type"])
        ok = structure_ok and not check_rule(model, rule)
        groups[label] = groups.get(label, True) and ok
    checks = [{"label": k, "ok": v} for k, v in groups.items()]
    checks.append({"label": "Dependencies OK", "ok": structure_ok})
    return [{"label": "Policy compliance", "ok": all(c["ok"] for c in checks)}] + checks


def _service_of(res, service):
    """Best-known service id: the released workflow's, else the last draft's, else what the caller gave."""
    if res.workflow:
        return res.workflow.service
    for r in reversed(res.rounds):
        if r.workflow:
            return r.workflow.service
    return service


def process_request(rid, text, service, llm):
    """Runs in the background. Any crash ends as 'failed', never as 'released'."""
    db.set_status(rid, "running")

    def on_round(r):
        db.add_round(rid, r)
        n = len(r.violations)
        db.log_event(rid, "system", f"Round {r.n}: " + ("passed all rule checks" if not n else f"rejected ({n} violation{'s' if n != 1 else ''})"))

    try:
        res = run(text, llm, service=service, max_rounds=int(os.getenv("MAX_REPAIR_ROUNDS", "3")), on_round=on_round)
        svc = _service_of(res, service)
        active = policies.active(svc) if svc else None
        wf = res.workflow.model_dump() if res.workflow else None
        db.finish(rid, res.status, wf, res.reason, len(res.rounds), service=svc,
                  policy_version=active["version"] if active else None)
        owner = db.get_request(rid)["user_id"]
        if res.status == "released":
            flow.activate(rid, wf)
            notify.notify(owner, "Request passed the automatic checks", "It is now with the approvers.", rid)
        else:
            db.log_event(rid, "system", f"Could not be verified automatically: {res.reason}. Referred to an officer.")
            notify.notify(owner, "Request needs officer review", res.reason, rid)
            notify.notify_role("office", "A request was referred to you", res.reason, rid)
    except Exception:
        db.finish(rid, "failed", None, "internal error", 0)
        db.log_event(rid, "system", "Internal error. Referred to an officer.")


@router.post("/requests", status_code=202)
def submit(body: RequestIn, background: BackgroundTasks, llm=Depends(get_llm),
           user=Depends(require_roles(*users.REQUESTER_ROLES))):
    rid = db.create_request(body.text, body.service, user["name"], user["id"])
    background.add_task(process_request, rid, body.text, body.service, llm)
    return {"request_id": rid, "status": "queued"}


def _load(rid, user):
    row = db.get_request(rid)
    # a request that exists but belongs to someone else looks exactly like one that does not exist
    if not row or (not is_staff(user) and row["user_id"] != user["id"]):
        raise HTTPException(status_code=404, detail="request not found")
    return row


def _task_view(t):
    return {"id": t["id"], "step_id": t["step_id"], "seq": t["seq"], "action": t["action"], "actor": t["actor"],
            "inputs": t["inputs"], "depends_on": t["depends_on"], "status": t["status"], "note": t["note"],
            "done_by": t["done_by"], "updated_at": t["updated_at"]}


def _status(r):
    shown = db.display_status(r)
    out = {"request_id": r["id"], "status": shown, "rounds_used": r["rounds_used"], "stage": r["stage"],
           "text": r["text"], "requester": r["requester"], "created_at": r["created_at"]}
    wf = None
    if r["status"] == "released":
        wf = json.loads(r["workflow"])
    elif shown == "officer_approved":
        wf = db.last_draft(r["id"])  # released by an officer: NOT auto-verified, so flagged
        out["override"] = True
    if wf:
        info = rules_info(wf["service"], r["policy_version"])
        out.update(service=wf["service"], workflow=wf, policy_version=info["version"] if info else None,
                   checks=checks_for(wf, r["policy_version"]), tasks=[_task_view(t) for t in flow.get_tasks(r["id"])],
                   documents=flow.list_documents(r["id"]))
    if r["status"] in ("referred", "failed"):
        out["reason"] = r["reason"]
    if r["decision"]:
        out["decision"] = {"type": r["decision"], "note": r["decision_note"], "by": r["decided_by"], "at": r["decided_at"]}
    if r.get("booking"):
        b = json.loads(r["booking"])
        lab = labs.get_lab(b["lab_id"], include_inactive=True)
        b["lab_name"] = lab["name"] if lab else None
        b["lab_code"] = lab["code"] if lab else None
        rec = labs.list_bookings(request_id=r["id"])
        b["booking_id"] = rec[0]["id"] if rec else None
        b["booking_status"] = rec[0]["status"] if rec else None
        out["booking"] = b
    out["events"] = [{"time": e["ts"], "actor": e["actor"], "event": e["event"]} for e in db.get_events(r["id"])]
    return out


@router.get("/requests/{rid}")
def status(rid: str, user=Depends(current_user)):
    return _status(_load(rid, user))


def remove_request_files(paths):
    from pathlib import Path
    for p in paths:
        try:
            Path(p).unlink(missing_ok=True)
        except OSError:
            pass  # a file that cannot be removed must not block deleting the record


@router.delete("/requests/{rid}")
def delete_request(rid: str, user=Depends(current_user)):
    """The person who made a request may delete it; an admin may delete any. Officers and approvers may not."""
    if not set(user["roles"]) & (users.REQUESTER_ROLES | {"admin"}):
        raise HTTPException(status_code=403, detail="your role cannot delete requests")
    r = _load(rid, user)
    if r["status"] in ("queued", "running"):
        raise HTTPException(status_code=409, detail="this request is still being checked; try again in a moment")
    if labs.list_bookings(request_id=rid, status="confirmed"):
        raise HTTPException(status_code=409, detail="this request has a confirmed booking; cancel the booking first")
    remove_request_files(db.delete_request(rid))
    notify.audit(user["name"], "request.deleted", "request", rid)
    return {"ok": True, "deleted": rid}


@router.get("/requests/{rid}/trace")
def trace(rid: str, user=Depends(current_user)):
    r = _load(rid, user)
    staff = is_staff(user)
    rounds = [{"round": x["round_no"], "raw": x["raw"] if staff else None, "violations": json.loads(x["violations"])}
              for x in db.get_rounds(rid)]
    audit = [{"time": e["ts"], "event": f"{e['actor']}: {e['event']}"} for e in db.get_events(rid)]
    return {"request_id": rid, "text": r["text"], "status": db.display_status(r), "requester": r["requester"],
            "service": r["service"], "created_at": r["created_at"], "reason": r["reason"],
            "rules": rules_info(r["service"], r["policy_version"]), "rounds": rounds, "audit": audit}


def _row(r):
    return {"id": r["id"], "requester": r["requester"], "service": r["service"], "status": db.display_status(r),
            "stage": r["stage"], "text": r["text"], "created_at": r["created_at"]}


@router.get("/my-requests")
def my_requests(limit: int = 50, user=Depends(require_roles(*users.REQUESTER_ROLES))):
    return [_row(r) for r in db.list_requests("all", user_id=user["id"], limit=min(limit, 200))]


OFFICER = require_roles(*users.OFFICER_ROLES)


@router.get("/requests", dependencies=[Depends(OFFICER)])
def list_all(bucket: str = "all", q: str | None = None, limit: int = 100):
    if bucket not in db.BUCKETS:
        raise HTTPException(status_code=422, detail=f"bucket must be one of {sorted(db.BUCKETS)}")
    return [_row(r) for r in db.list_requests(bucket, q=q, limit=min(limit, 500))]


@router.get("/stats", dependencies=[Depends(OFFICER)])
def stats():
    return db.stats()


def _decide(rid, decision, body: DecisionIn, user):
    r = _load(rid, user)
    if r["status"] not in ("referred", "failed") or r["decision"]:
        raise HTTPException(status_code=409, detail="only an undecided referred request can be decided")
    draft = db.last_draft(rid)
    if decision == "approved" and not draft:
        raise HTTPException(status_code=409, detail="there is no draft to release; use resolve instead")
    db.decide(rid, decision, body.note.strip(), user["name"])
    if decision == "approved":
        flow.activate(rid, draft)  # the officer carries the responsibility; steps are then tracked as usual
    return _status(db.get_request(rid))


@router.post("/requests/{rid}/approve")
def approve(rid: str, body: DecisionIn, user=Depends(OFFICER)):
    """Officer takes responsibility for releasing the last draft. It stays flagged as not auto-verified."""
    return _decide(rid, "approved", body, user)


@router.post("/requests/{rid}/resolve")
def resolve(rid: str, body: DecisionIn, user=Depends(OFFICER)):
    """Officer handled it outside the system; nothing is released."""
    return _decide(rid, "resolved", body, user)


# ---- public information -------------------------------------------------------------------------
@router.get("/config")
def config():
    return {"app_name": os.getenv("APP_NAME", "Lab Booking"),
            "tagline": os.getenv("APP_TAGLINE", "Verified bookings, fewer clashes.")}


@router.get("/services")
def services():
    return _services()


@router.get("/catalogue")
def catalogue():
    """The closed list of actions and roles a rule may mention (used by the admin rule editor)."""
    cat = load_catalogue()
    return {"actions": {k: v.get("description", "") for k, v in cat["actions"].items()}, "actors": cat["actors"]}


@router.get("/policies")
def public_policies():
    """Every service with its current rules, version and date, so students can see what applies to them."""
    policies.sync_from_yaml()
    by_service = {p["service"]: p for p in policies.list_active()}
    out = []
    for s in _services():
        p = by_service.get(s["id"])
        out.append({"service": s["id"], "name": s["name"], "description": s["description"], "has_rules": bool(p),
                    "version": f"v{p['version']}" if p else None, "label": p["label"] if p else None,
                    "updated_at": p["created_at"] if p else None, "note": p["note"] if p else None,
                    "rules": [{"id": r["id"], "type": r["type"], "message": r["message"]} for r in p["rules"]] if p else []})
    return out


@router.get("/announcements")
def announcements(limit: int = 20):
    return policies.list_announcements(min(limit, 100))


@router.get("/services/{sid}/rules")
def service_rules(sid: str):
    info = rules_info(sid)
    if not info:
        raise HTTPException(status_code=404, detail=f"no rules defined for '{sid}'")
    return info
