"""Labs, availability, bookings, notifications and the audit log."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse

from src.api.deps import current_user, require_roles
from src.api.routes import get_llm, process_request
from src.api.schemas import BookingIn, CancelIn, ClosureIn, DepartmentIn, LabIn, LabPatch, ReadIn
from src.storage import db, labs, notify

from fastapi import BackgroundTasks

router = APIRouter(prefix="/api/v1")
FACULTY = require_roles("faculty")
ADMIN = require_roles("admin")
LAB_STAFF = require_roles("admin", "lab_incharge")


def _lab_or_404(lab_id, include_inactive=False):
    lab = labs.get_lab(lab_id, include_inactive=include_inactive)
    if not lab:
        raise HTTPException(status_code=404, detail="lab not found")
    return lab


def _wrap(fn, *a, **k):
    try:
        return fn(*a, **k)
    except labs.LabError as e:
        raise HTTPException(status_code=422, detail=str(e))


# ---- catalogue ------------------------------------------------------------------------------------
@router.get("/departments")
def departments(user=Depends(current_user)):
    return labs.list_departments()


@router.post("/admin/departments", status_code=201)
def add_department(body: DepartmentIn, user=Depends(ADMIN)):
    d = _wrap(labs.create_department, body.code, body.name)
    notify.audit(user["name"], "department.created", "department", d["id"], d["code"])
    return d


@router.get("/labs")
def list_labs(include_inactive: bool = False, department_id: int | None = None, user=Depends(current_user)):
    show_all = include_inactive and bool(set(user["roles"]) & {"admin", "lab_incharge"})
    return labs.list_labs(include_inactive=show_all, department_id=department_id)


@router.get("/labs/{lab_id}")
def get_lab(lab_id: int, user=Depends(current_user)):
    return _lab_or_404(lab_id, include_inactive=bool(set(user["roles"]) & {"admin", "lab_incharge"}))


@router.get("/labs/{lab_id}/availability")
def availability(lab_id: int, date: str, user=Depends(current_user)):
    out = labs.availability(lab_id, date)
    if out is None:
        raise HTTPException(status_code=404, detail="lab not found, or the date is not YYYY-MM-DD")
    return out


@router.post("/labs", status_code=201)
def create_lab(body: LabIn, user=Depends(LAB_STAFF)):
    data = body.model_dump()
    if "admin" not in user["roles"]:
        data["incharge_user_id"] = user["id"]  # a lab in-charge can only create labs they will run
    lab = _wrap(labs.create_lab, data)
    notify.audit(user["name"], "lab.created", "lab", lab["id"], lab["code"])
    return lab


@router.put("/labs/{lab_id}")
def update_lab(lab_id: int, body: LabPatch, user=Depends(LAB_STAFF)):
    lab = _lab_or_404(lab_id, include_inactive=True)
    if not labs.manages(user, lab):
        raise HTTPException(status_code=404, detail="lab not found")
    data = body.model_dump(exclude_unset=True)
    if "incharge_user_id" in data and "admin" not in user["roles"]:
        raise HTTPException(status_code=403, detail="only an admin can change who runs a lab")
    if "active" in data:
        data["active"] = 1 if data["active"] else 0
    out = _wrap(labs.update_lab, lab_id, data)
    notify.audit(user["name"], "lab.updated", "lab", lab_id, ", ".join(sorted(data)))
    return out


# ---- closures ---------------------------------------------------------------------------------------
@router.post("/closures", status_code=201)
def add_closure(body: ClosureIn, user=Depends(LAB_STAFF)):
    if body.lab_id is None:
        if "admin" not in user["roles"]:
            raise HTTPException(status_code=403, detail="only an admin can close every lab")
    elif not labs.manages(user, _lab_or_404(body.lab_id, include_inactive=True)):
        raise HTTPException(status_code=404, detail="lab not found")
    out = _wrap(labs.add_closure, body.lab_id, body.start_date, body.end_date, body.reason, user["name"], body.cancel_affected)
    notify.audit(user["name"], "closure.created", "lab", body.lab_id, f"{body.start_date}..{body.end_date}: {body.reason}")
    return out


@router.delete("/closures/{closure_id}")
def delete_closure(closure_id: int, user=Depends(LAB_STAFF)):
    c = labs.get_closure(closure_id)
    if not c:
        raise HTTPException(status_code=404, detail="closure not found")
    if c["lab_id"] is None:
        if "admin" not in user["roles"]:
            raise HTTPException(status_code=403, detail="only an admin can remove a closure of every lab")
    elif not labs.manages(user, _lab_or_404(c["lab_id"], include_inactive=True)):
        raise HTTPException(status_code=404, detail="closure not found")
    labs.delete_closure(closure_id)
    notify.audit(user["name"], "closure.deleted", "lab", c["lab_id"], c["reason"])
    return {"ok": True}


# ---- bookings -----------------------------------------------------------------------------------------
@router.post("/bookings", status_code=202)
def request_booking(body: BookingIn, background: BackgroundTasks, llm=Depends(get_llm), user=Depends(FACULTY)):
    """Deterministic checks first (no LLM). Only a request that passes them gets a generated workflow."""
    problems = labs.validate_booking(user["id"], body.lab_id, body.date, body.start, body.end, body.attendees)
    if problems:
        return JSONResponse(status_code=422, content={"error": {"code": "BOOKING_INVALID",
                            "message": "this booking cannot be requested", "violations": problems}})
    lab = labs.get_lab(body.lab_id)
    booking = body.model_dump()
    text_ = (f"Book {lab['name']} ({lab['code']}) on {body.date} from {body.start} to {body.end} for {body.attendees} "
             f"attendees. Purpose: {body.purpose}")
    rid = db.create_request(text_, "lab_booking", user["name"], user["id"], booking=booking)
    notify.audit(user["name"], "booking.requested", "request", rid, text_)
    background.add_task(process_request, rid, text_, "lab_booking", llm)
    return {"request_id": rid, "status": "queued"}


@router.get("/bookings")
def my_bookings(scope: str = "mine", status: str | None = None, user=Depends(current_user)):
    if status not in (None, "confirmed", "cancelled"):
        raise HTTPException(status_code=422, detail="status must be confirmed or cancelled")
    if scope == "mine":
        return labs.list_bookings(user_id=user["id"], status=status)
    if scope == "managed":
        ids = labs.managed_lab_ids(user)
        if ids is None:
            return labs.list_bookings(status=status)
        if not ids:
            return []
        return [b for b in labs.list_bookings(status=status) if b["lab_id"] in ids]
    raise HTTPException(status_code=422, detail="scope must be mine or managed")


@router.post("/bookings/{booking_id}/cancel")
def cancel(booking_id: int, body: CancelIn, user=Depends(current_user)):
    ok, msg = labs.cancel_booking(booking_id, user, body.reason.strip())
    if not ok:
        raise HTTPException(status_code=404 if "not found" in msg else 409, detail=msg)
    return {"ok": True}


# ---- notifications and audit -------------------------------------------------------------------------------
@router.get("/notifications")
def notifications(user=Depends(current_user)):
    return {"unread": notify.unread_count(user["id"]), "items": notify.list_notifications(user["id"])}


@router.post("/notifications/read")
def read_notifications(body: ReadIn, user=Depends(current_user)):
    notify.mark_read(user["id"], body.id)
    return {"ok": True}


@router.get("/admin/audit")
def audit_log(limit: int = 200, action: str | None = None, entity: str | None = None, user=Depends(ADMIN)):
    return notify.list_audit(min(limit, 1000), action, entity)
