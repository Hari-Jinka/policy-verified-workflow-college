"""Admin only: publish rule versions, announcements, accounts."""
import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from src.api.deps import require_roles
from src import policy_extract
from src.api.routes import _services, get_llm, remove_request_files
from src.api.schemas import ActiveIn, NoticeIn, PolicyIn, ReviewIn, StaffIn, UserPatch
from src.storage import db, notify, policies, users
from src.verifier.engine import validate_rules

router = APIRouter(prefix="/api/v1/admin")
ADMIN = require_roles("admin")


@router.get("/policies/{service}")
def policy_history(service: str, user=Depends(ADMIN)):
    policies.sync_from_yaml()
    return policies.history(service)


@router.post("/policies", status_code=201)
def publish_policy(body: PolicyIn, user=Depends(ADMIN)):
    if body.service not in {s["id"] for s in _services()}:
        raise HTTPException(status_code=422, detail=f"unknown service '{body.service}'")
    errors = validate_rules(body.rules)
    if errors:
        raise HTTPException(status_code=422, detail="; ".join(errors[:6]))
    policies.sync_from_yaml()
    out = policies.publish(body.service, body.rules, body.note, user["name"], body.label)
    notify.audit(user["name"], "policy.published", "policy", body.service, f"version {out['version']}")
    return out


@router.post("/policies/{policy_id}/activate")
def activate_policy(policy_id: int, user=Depends(ADMIN)):
    p = policies.activate(policy_id, user["name"])
    if not p:
        raise HTTPException(status_code=404, detail="policy version not found")
    notify.audit(user["name"], "policy.activated", "policy", policy_id, f"{p['service']} version {p['version']}")
    return p


@router.post("/announcements", status_code=201)
def announce(body: NoticeIn, user=Depends(ADMIN)):
    policies.add_announcement("notice", body.title, body.body, user["name"])
    return {"ok": True}


@router.get("/users")
def all_users(user=Depends(ADMIN)):
    return users.list_users()


@router.post("/users", status_code=201)
def add_user(body: StaffIn, user=Depends(ADMIN)):
    try:
        out = users.create_user(body.username, body.name, body.role, body.password, body.roll_no)
        notify.audit(user["name"], "user.created", "user", out["id"], f"{out['username']} ({out['role']})")
        return out
    except ValueError as e:
        raise HTTPException(status_code=409 if "taken" in str(e) else 422, detail=str(e))


@router.post("/users/{user_id}/active")
def set_active(user_id: int, body: ActiveIn, user=Depends(ADMIN)):
    if user_id == user["id"] and not body.active:
        raise HTTPException(status_code=409, detail="you cannot deactivate yourself")
    users.set_active(user_id, body.active)
    return {"ok": True}


@router.delete("/users/{user_id}")
def delete_user(user_id: int, delete_requests: bool = False, user=Depends(ADMIN)):
    """Delete an account. Safe-guards: not yourself, and never the last active admin.
    Their requests are kept for the record unless delete_requests=true."""
    target = users.get_user(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="person not found")
    if user_id == user["id"]:
        raise HTTPException(status_code=409, detail="you cannot delete your own account")
    if target["role"] == "admin" and target["active"] and users.count_active_admins() <= 1:
        raise HTTPException(status_code=409, detail="you cannot delete the last active admin")
    removed = 0
    if delete_requests:
        for rid in db.request_ids_of_user(user_id):
            remove_request_files(db.delete_request(rid))
            removed += 1
    users.delete_user(user_id)
    notify.audit(user["name"], "user.deleted", "user", user_id, target["username"])
    return {"ok": True, "deleted": target["username"], "requests_deleted": removed}


@router.patch("/users/{user_id}")
def patch_user(user_id: int, body: UserPatch, user=Depends(ADMIN)):
    """Extra roles (a person can be faculty and also a lab in-charge) and the department."""
    target = users.get_user(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="person not found")
    data = body.model_dump(exclude_unset=True)
    if "roles" in data:
        if user_id == user["id"] and "admin" not in (data["roles"] + [target["role"]]):
            raise HTTPException(status_code=409, detail="you cannot remove your own admin role")
        try:
            users.set_extra_roles(user_id, data["roles"])
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))
    if "department_id" in data:
        users.set_department(user_id, data["department_id"])
    notify.audit(user["name"], "user.updated", "user", user_id, ", ".join(sorted(data)))
    return next(u for u in users.list_users() if u["id"] == user_id)


# ---- policy documents: an LLM proposes, a different, authorised person decides ------------------------
REVIEWER = require_roles("policy_reviewer")
DRAFT_VIEWER = require_roles("admin", "policy_reviewer")


@router.post("/policy-drafts", status_code=201)
async def upload_policy(service: str = Form(...), file: UploadFile = File(...), llm=Depends(get_llm), user=Depends(ADMIN)):
    if service not in {s["id"] for s in _services()}:
        raise HTTPException(status_code=422, detail=f"unknown service '{service}'")
    data = await file.read(int(os.getenv("MAX_UPLOAD_MB", "5")) * 1024 * 1024 + 1)
    if len(data) > int(os.getenv("MAX_UPLOAD_MB", "5")) * 1024 * 1024:
        raise HTTPException(status_code=413, detail="file is too large")
    try:
        doc = policy_extract.extract_text(file.filename or "", data)
        rules, skipped = policy_extract.propose_rules(doc, llm, prefix=service[:3].upper())
    except policy_extract.ExtractError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:  # LLM down, timeout, quota: nothing is saved
        raise HTTPException(status_code=502, detail=f"the language model could not be used: {type(e).__name__}")
    if not rules:
        raise HTTPException(status_code=422, detail="no valid rules could be extracted from this document")
    draft = policies.add_draft(service, rules, "Proposed by the language model from an uploaded document; needs review",
                               user["name"], (file.filename or "document")[:200])
    notify.audit(user["name"], "policy.draft_created", "policy", draft["id"], f"{service}: {len(rules)} rules from {draft['source_file']}")
    notify.notify_role("policy_reviewer", "A policy draft needs review", f"{service}: {len(rules)} proposed rules")
    return {"draft": draft, "skipped": skipped}


@router.get("/policy-drafts")
def list_drafts(user=Depends(DRAFT_VIEWER)):
    return policies.list_drafts()


def _draft_or_404(pid):
    d = policies.get_policy(pid)
    if not d or d["status"] != "draft":
        raise HTTPException(status_code=404, detail="draft not found")
    return d


@router.post("/policy-drafts/{pid}/publish")
def publish_draft(pid: int, body: ReviewIn, user=Depends(REVIEWER)):
    d = _draft_or_404(pid)
    if d["created_by"] == user["name"]:
        raise HTTPException(status_code=403, detail="the person who uploaded a draft cannot also approve it")
    rules = body.rules if body.rules is not None else d["rules"]
    errors = validate_rules(rules)
    if errors:
        raise HTTPException(status_code=422, detail="; ".join(errors[:6]))
    policies.sync_from_yaml()
    out = policies.publish(d["service"], rules, body.note or f"Reviewed from {d['source_file']}", d["created_by"],
                           source="llm", reviewed_by=user["name"])
    policies.close_draft(pid, "published", user["name"])
    notify.audit(user["name"], "policy.draft_published", "policy", d["service"], f"version {out['version']}, uploaded by {d['created_by']}")
    return out


@router.post("/policy-drafts/{pid}/reject")
def reject_draft(pid: int, body: ReviewIn, user=Depends(REVIEWER)):
    _draft_or_404(pid)
    policies.close_draft(pid, "rejected", user["name"])
    notify.audit(user["name"], "policy.draft_rejected", "policy", pid, body.note)
    return {"ok": True}
