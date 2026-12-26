"""Admin only: publish rule versions, announcements, accounts."""
from fastapi import APIRouter, Depends, HTTPException

from src.api.deps import require_roles
from src.api.routes import _services
from src.api.schemas import ActiveIn, NoticeIn, PolicyIn, StaffIn
from src.storage import policies, users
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
    return policies.publish(body.service, body.rules, body.note, user["name"], body.label)


@router.post("/policies/{policy_id}/activate")
def activate_policy(policy_id: int, user=Depends(ADMIN)):
    p = policies.activate(policy_id, user["name"])
    if not p:
        raise HTTPException(status_code=404, detail="policy version not found")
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
        return users.create_user(body.username, body.name, body.role, body.password, body.roll_no)
    except ValueError as e:
        raise HTTPException(status_code=409 if "taken" in str(e) else 422, detail=str(e))


@router.post("/users/{user_id}/active")
def set_active(user_id: int, body: ActiveIn, user=Depends(ADMIN)):
    if user_id == user["id"] and not body.active:
        raise HTTPException(status_code=409, detail="you cannot deactivate yourself")
    users.set_active(user_id, body.active)
    return {"ok": True}
