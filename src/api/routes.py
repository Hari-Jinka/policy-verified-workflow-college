import hmac
import json
import os

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException

from src.api.schemas import DecisionIn, RequestIn
from src.generator.llm_client import make_client_from_env
from src.loop.orchestrator import run
from src.storage import db
from src.verifier.engine import ROOT, check_rule, check_structure, load_catalogue, load_rules, load_yaml
from src.verifier.models import Workflow

router = APIRouter(prefix="/api/v1")

# What each rule type means to a student/officer (shown as a checklist).
CHECK_LABEL = {
    "required_approvals": "Required approvals",
    "approval_order": "Approval order",
    "action_before": "Step order",
    "required_inputs": "Required documents",
    "action_actor": "Responsible roles",
}


def require_officer(x_officer_key: str | None = Header(default=None)):
    """v0 shared-key gate for officer endpoints. Replace with real login before any real deployment."""
    expected = os.getenv("OFFICER_KEY", "officer-dev")
    if not x_officer_key or not hmac.compare_digest(x_officer_key, expected):
        raise HTTPException(status_code=401, detail="officer key missing or wrong")


def rules_info(service):
    """Rules + version for a service, or None if the college has not defined any."""
    if not service:
        return None
    try:
        data = load_yaml(ROOT / "rules" / f"{service}.yaml")
    except FileNotFoundError:
        return None
    return {"service": service, "version": str(data.get("version", "")),
            "rules": [{"id": r["id"], "type": r["type"], "message": r["message"]} for r in data["rules"]]}


def checks_for(wf):
    """Re-run the deterministic checks on a workflow and group them into a readable checklist."""
    model = Workflow(**wf)
    structure_ok = not check_structure(model, load_catalogue())
    groups = {}
    try:
        rules = load_rules(model.service)
    except FileNotFoundError:
        rules = []
    for rule in rules:
        label = CHECK_LABEL.get(rule["type"], rule["type"])
        ok = structure_ok and not check_rule(model, rule)
        groups[label] = groups.get(label, True) and ok
    checks = [{"label": k, "ok": v} for k, v in groups.items()]
    checks.append({"label": "Dependencies OK", "ok": structure_ok})
    return [{"label": "Policy compliance", "ok": all(c["ok"] for c in checks)}] + checks


def get_llm():
    return make_client_from_env()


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
    try:
        res = run(text, llm, service=service, max_rounds=int(os.getenv("MAX_REPAIR_ROUNDS", "3")),
                  on_round=lambda r: db.add_round(rid, r))
        db.finish(rid, res.status, res.workflow.model_dump() if res.workflow else None, res.reason,
                  len(res.rounds), service=_service_of(res, service))
    except Exception:
        db.finish(rid, "failed", None, "internal error", 0)


@router.post("/requests", status_code=202)
def submit(body: RequestIn, background: BackgroundTasks, llm=Depends(get_llm)):
    rid = db.create_request(body.text, body.service, (body.requester or "").strip() or None)
    background.add_task(process_request, rid, body.text, body.service, llm)
    return {"request_id": rid, "status": "queued"}


def _load(rid):
    row = db.get_request(rid)
    if not row:
        raise HTTPException(status_code=404, detail="request not found")
    return row


@router.get("/requests/{rid}")
def status(rid: str):
    r = _load(rid)
    shown = db.display_status(r)
    out = {"request_id": r["id"], "status": shown, "rounds_used": r["rounds_used"]}
    wf = None
    if r["status"] == "released":
        wf = json.loads(r["workflow"])
    elif shown == "officer_approved":
        wf = db.last_draft(rid)  # released by an officer: NOT auto-verified, so flagged
        out["override"] = True
    if wf:
        info = rules_info(wf["service"])
        out.update(service=wf["service"], workflow=wf, policy_version=info["version"] if info else None,
                   checks=checks_for(wf))
    if r["status"] in ("referred", "failed"):
        out["reason"] = r["reason"]
    if r["decision"]:
        out["decision"] = {"type": r["decision"], "note": r["decision_note"], "by": r["decided_by"],
                           "at": r["decided_at"]}
    return out


@router.get("/requests/{rid}/trace")
def trace(rid: str):
    r = _load(rid)
    rounds = [{"round": x["round_no"], "raw": x["raw"], "violations": json.loads(x["violations"])}
              for x in db.get_rounds(rid)]
    audit = [{"time": r["created_at"], "event": f"Request submitted by {r['requester'] or 'unknown'}"}]
    for x in rounds:
        n = len(x["violations"])
        audit.append({"time": None, "event": f"Round {x['round']}: " + (
            "passed all checks" if not n else f"rejected ({n} violation{'s' if n != 1 else ''})")})
    if r["finished_at"]:
        audit.append({"time": r["finished_at"], "event": f"System outcome: {r['status']}"
                      + (f" - {r['reason']}" if r["reason"] else "")})
    if r["decision"]:
        audit.append({"time": r["decided_at"], "event": f"Officer {r['decided_by'] or ''} {r['decision']}: {r['decision_note']}".replace("  ", " ")})
    return {"request_id": rid, "text": r["text"], "status": db.display_status(r), "requester": r["requester"],
            "service": r["service"], "created_at": r["created_at"], "reason": r["reason"],
            "rules": rules_info(r["service"]), "rounds": rounds, "audit": audit}


def _row(r):
    return {"id": r["id"], "requester": r["requester"], "service": r["service"], "status": db.display_status(r),
            "text": r["text"], "created_at": r["created_at"]}


@router.get("/my-requests")
def my_requests(requester: str, limit: int = 50):
    """v0: a student's own requests by the name they typed. Needs real login before production."""
    return [_row(r) for r in db.list_requests("all", requester=requester, limit=min(limit, 200))]


@router.get("/requests", dependencies=[Depends(require_officer)])
def list_all(bucket: str = "all", q: str | None = None, limit: int = 100):
    if bucket not in db.BUCKETS:
        raise HTTPException(status_code=422, detail=f"bucket must be one of {sorted(db.BUCKETS)}")
    return [_row(r) for r in db.list_requests(bucket, q=q, limit=min(limit, 500))]


@router.get("/stats", dependencies=[Depends(require_officer)])
def stats():
    return db.stats()


def _decide(rid, decision, body: DecisionIn):
    r = _load(rid)
    if r["status"] not in ("referred", "failed") or r["decision"]:
        raise HTTPException(status_code=409, detail="only an undecided referred request can be decided")
    if decision == "approved" and not db.last_draft(rid):
        raise HTTPException(status_code=409, detail="there is no draft to release; use resolve instead")
    db.decide(rid, decision, body.note.strip(), (body.officer or "officer").strip())
    return status(rid)


@router.post("/requests/{rid}/approve", dependencies=[Depends(require_officer)])
def approve(rid: str, body: DecisionIn):
    """Officer takes responsibility for releasing the last draft. It stays flagged as not auto-verified."""
    return _decide(rid, "approved", body)


@router.post("/requests/{rid}/resolve", dependencies=[Depends(require_officer)])
def resolve(rid: str, body: DecisionIn):
    """Officer handled it outside the system; nothing is released."""
    return _decide(rid, "resolved", body)


@router.get("/config")
def config():
    return {"app_name": os.getenv("APP_NAME", "College Services"),
            "tagline": os.getenv("APP_TAGLINE", "Smart Workflows. Better Services.")}


@router.get("/services")
def services():
    return load_yaml(ROOT / "catalogue" / "services.yaml")["services"]


@router.get("/services/{sid}/rules")
def service_rules(sid: str):
    info = rules_info(sid)
    if not info:
        raise HTTPException(status_code=404, detail=f"no rules defined for '{sid}'")
    return info
