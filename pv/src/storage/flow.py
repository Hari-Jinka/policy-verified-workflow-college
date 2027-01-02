"""Execution of a released workflow: one task per step, documents the student uploads, and the timeline.

Task lifecycle: waiting -> ready -> done | rejected | cancelled.
A task becomes ready when every step it depends on is done. Steps owned by 'system' complete themselves."""
import json
from datetime import datetime, timezone

from sqlalchemy import text

from . import db, labs, notify
from .database import connect

REQUESTER_ACTORS = {"student", "faculty"}


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _task(r):
    d = dict(r)
    d["inputs"], d["depends_on"] = json.loads(d["inputs"]), json.loads(d["depends_on"])
    return d


def get_tasks(rid):
    with connect() as c:
        rows = c.execute(text("SELECT * FROM tasks WHERE request_id=:r ORDER BY seq"), {"r": rid}).mappings().all()
    return [_task(r) for r in rows]


def get_task(task_id):
    with connect() as c:
        r = c.execute(text("SELECT * FROM tasks WHERE id=:i"), {"i": task_id}).mappings().first()
    return _task(r) if r else None


def activate(rid, workflow):
    """Create the tasks for a released workflow (idempotent) and start it."""
    if get_tasks(rid):
        return
    with connect() as c:
        for i, s in enumerate(workflow["steps"], 1):
            c.execute(text("INSERT INTO tasks(request_id,step_id,seq,action,actor,inputs,depends_on,status,updated_at) "
                           "VALUES (:r,:sid,:seq,:a,:ac,:inp,:dep,'waiting',:now)"),
                      dict(r=rid, sid=s["id"], seq=i, a=s["action"], ac=s["actor"], inp=json.dumps(s.get("inputs") or []),
                           dep=json.dumps(s.get("depends_on") or []), now=_now()))
    db.set_stage(rid, "in_progress")
    db.log_event(rid, "system", f"Workflow started: {len(workflow['steps'])} steps")
    req = db.get_request(rid)
    if req and req.get("booking"):
        # the structured booking form already captured what the form step asks for
        for t in get_tasks(rid):
            if t["action"] == "submit_form" and t["actor"] in REQUESTER_ACTORS:
                _set(t["id"], "done", by=req["requester"])
                db.log_event(rid, req["requester"] or "requester", "Form submitted (booking details)")
    advance(rid)


def _set(task_id, status, by=None, note=None, only_from=None):
    sql = "UPDATE tasks SET status=:s, done_by=COALESCE(:by, done_by), note=COALESCE(:n, note), updated_at=:now WHERE id=:i"
    if only_from:
        sql += " AND status=:f"
    with connect() as c:
        res = c.execute(text(sql), dict(s=status, by=by, n=note, now=_now(), i=task_id, f=only_from))
    return res.rowcount == 1


def advance(rid):
    """Promote waiting tasks whose dependencies are done, auto-complete system steps, finish the request."""
    while True:
        tasks = get_tasks(rid)
        done = {t["step_id"] for t in tasks if t["status"] == "done"}
        changed = False
        for t in tasks:
            if t["status"] == "waiting" and all(d in done for d in t["depends_on"]):
                if _set(t["id"], "ready", only_from="waiting"):
                    changed = True
                    if t["actor"] != "system":
                        _notify_ready(rid, t)
            elif t["status"] == "ready" and t["actor"] == "system":
                if t["action"].startswith("notify") and _is_booking(rid) and _pending_real_work(tasks, t):
                    continue  # the confirmation is sent only after every human step is done
                if t["action"].startswith("notify") and _is_booking(rid) and not _gate(rid):
                    return
                if _set(t["id"], "done", by="system", only_from="ready"):
                    db.log_event(rid, "system", _title(t) + " (automatic)")
                    changed = True
        if not changed:
            break
    tasks = get_tasks(rid)
    if tasks and all(t["status"] == "done" for t in tasks):
        if _is_booking(rid) and not _gate(rid):
            return
        db.set_stage(rid, "completed")
        db.log_event(rid, "system", "Request completed")


def _is_booking(rid):
    r = db.get_request(rid)
    return bool(r and r.get("booking"))


def _pending_real_work(tasks, this):
    """True while any step other than automatic notices is unfinished."""
    return any(t["status"] != "done" and t["id"] != this["id"] and not (t["actor"] == "system" and t["action"].startswith("notify"))
               for t in tasks)


def _gate(rid):
    """Execution gate for lab bookings: create the booking (re-validated, in one transaction) or stop the request."""
    ok, msg = labs.execute_booking(rid)
    req = db.get_request(rid)
    if ok:
        if msg != "already booked":
            db.log_event(rid, "system", "Booking confirmed: " + msg)
            notify.notify(req["user_id"], "Booking confirmed", req["text"], rid)
        return True
    with connect() as c:
        c.execute(text("UPDATE tasks SET status='cancelled', updated_at=:now WHERE request_id=:r AND status IN ('waiting','ready')"),
                  dict(now=_now(), r=rid))
    db.set_stage(rid, "rejected")
    db.log_event(rid, "system", "Booking could not be confirmed: " + msg)
    notify.notify(req["user_id"], "Booking could not be confirmed", msg, rid)
    notify.audit("system", "booking.failed", "request", rid, msg)
    return False


def _notify_ready(rid, t):
    req = db.get_request(rid)
    if t["actor"] in REQUESTER_ACTORS:
        notify.notify(req["user_id"], "Action needed on your request", f"Step: {_title(t)}", rid)
        return
    only = None
    if t["actor"] == "lab_incharge" and req.get("booking"):
        lab = labs.get_lab(json.loads(req["booking"])["lab_id"], include_inactive=True)
        only = lab["incharge_user_id"] if lab else None
    notify.notify_role(t["actor"], "A request needs your decision", req["text"][:200], rid, only_user=only)


def _title(t):
    return {"submit_form": "Form submitted", "verify_documents": "Documents verified", "request_approval": "Approved",
            "confirm_availability": "Availability confirmed", "notify_student": "Student notified",
            "notify_requester": "Requester notified"}.get(t["action"], t["action"])


def complete(task_id, by_name, approved=True, note=None):
    """Mark a ready task done (approved) or rejected. Returns False if it was not ready (e.g. decided twice)."""
    t = get_task(task_id)
    if not t:
        return False
    if approved:
        if not _set(task_id, "done", by=by_name, note=note, only_from="ready"):
            return False
        db.log_event(t["request_id"], by_name, _title(t) + (f": {note}" if note else ""))
        advance(t["request_id"])
    else:
        if not _set(task_id, "rejected", by=by_name, note=note, only_from="ready"):
            return False
        with connect() as c:
            c.execute(text("UPDATE tasks SET status='cancelled', updated_at=:now WHERE request_id=:r AND status IN ('waiting','ready')"),
                      dict(now=_now(), r=t["request_id"]))
        db.set_stage(t["request_id"], "rejected")
        db.log_event(t["request_id"], by_name, f"Rejected at step {t['seq']} ({t['action']}): {note}")
        req = db.get_request(t["request_id"])
        notify.notify(req["user_id"], "Your request was rejected", f"{by_name}: {note}", t["request_id"])
    return True


def may_act(task, user):
    """A person may decide a task only if they hold its role; a lab in-charge only for their own lab."""
    if task["actor"] not in user["roles"]:
        return False
    req = db.get_request(task["request_id"])
    if task["actor"] == "lab_incharge" and req and req.get("booking"):
        lab = labs.get_lab(json.loads(req["booking"])["lab_id"], include_inactive=True)
        return not lab or lab["incharge_user_id"] in (None, user["id"])
    return True


def inbox(user, limit=100):
    roles = sorted(set(user["roles"]))
    marks = ",".join(f":r{i}" for i in range(len(roles)))
    with connect() as c:
        rows = c.execute(text(
            "SELECT t.*, r.text AS request_text, r.requester, r.service, r.created_at AS requested_at, r.booking AS booking "
            f"FROM tasks t JOIN requests r ON r.id=t.request_id "
            f"WHERE t.status='ready' AND t.actor IN ({marks}) ORDER BY t.updated_at, t.id LIMIT :n"),
            {**{f"r{i}": r for i, r in enumerate(roles)}, "n": limit}).mappings().all()
    out = []
    for r in rows:
        t = _task(r)
        if may_act(t, user):
            t["booking"] = json.loads(t["booking"]) if t["booking"] else None
            out.append(t)
    return out


# ---- documents ---------------------------------------------------------------------------------
def add_document(rid, label, filename, stored_path, content_type, size, sha256, by):
    with connect() as c:
        c.execute(text("INSERT INTO documents(request_id,label,filename,stored_path,content_type,size,sha256,uploaded_by,uploaded_at) "
                       "VALUES (:r,:l,:f,:p,:ct,:sz,:sha,:by,:now)"),
                  dict(r=rid, l=label, f=filename, p=stored_path, ct=content_type, sz=size, sha=sha256, by=by, now=_now()))
        row = c.execute(text("SELECT id FROM documents WHERE request_id=:r ORDER BY id DESC LIMIT 1"), {"r": rid}).first()
    db.log_event(rid, by, f"Uploaded {label}: {filename}")
    return row[0]


def list_documents(rid):
    with connect() as c:
        rows = c.execute(text("SELECT id,request_id,label,filename,content_type,size,uploaded_by,uploaded_at "
                              "FROM documents WHERE request_id=:r ORDER BY id"), {"r": rid}).mappings().all()
    return [dict(r) for r in rows]


def get_document(doc_id):
    with connect() as c:
        r = c.execute(text("SELECT * FROM documents WHERE id=:i"), {"i": doc_id}).mappings().first()
    return dict(r) if r else None
