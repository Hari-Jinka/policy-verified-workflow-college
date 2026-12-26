"""Doing the work: uploads by the requester, the approver inbox, approve/reject, document download."""
import hashlib
import os
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from src.api.deps import current_user, is_staff, require_roles
from src.api.schemas import TaskDecisionIn
from src.storage import db, flow, users

router = APIRouter(prefix="/api/v1")

MAX_MB = int(os.getenv("MAX_UPLOAD_MB", "5"))
# extension -> the first bytes a genuine file of that type starts with
SIGNATURES = {".pdf": b"%PDF", ".png": b"\x89PNG", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff", ".docx": b"PK\x03\x04"}
REQUESTER = require_roles(*users.REQUESTER_ROLES)
APPROVER = require_roles(*users.APPROVER_ROLES)


def upload_dir():
    return Path(os.getenv("UPLOAD_DIR", "data/uploads"))


def _own_request(rid, user):
    r = db.get_request(rid)
    if not r or r["user_id"] != user["id"]:
        raise HTTPException(status_code=404, detail="request not found")
    return r


def _safe_name(name):
    name = os.path.basename(name or "file").replace("\\", "/").split("/")[-1]
    return re.sub(r"[^A-Za-z0-9._ -]", "_", name)[:120] or "file"


@router.post("/requests/{rid}/documents", status_code=201)
async def upload(rid: str, label: str = Form(...), file: UploadFile = File(...), user=Depends(REQUESTER)):
    _own_request(rid, user)
    tasks = flow.get_tasks(rid)
    open_submit = [t for t in tasks if t["actor"] in flow.REQUESTER_ACTORS and t["status"] == "ready"]
    if not open_submit:
        raise HTTPException(status_code=409, detail="this request is not waiting for documents from you")
    wanted = {i for t in open_submit for i in t["inputs"]}
    if label not in wanted:
        raise HTTPException(status_code=422, detail=f"label must be one of: {', '.join(sorted(wanted))}")
    ext = Path(file.filename or "").suffix.lower()
    if ext not in SIGNATURES:
        raise HTTPException(status_code=422, detail="allowed file types: pdf, png, jpg, jpeg, docx")
    data = await file.read(MAX_MB * 1024 * 1024 + 1)
    if len(data) > MAX_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"file is larger than {MAX_MB} MB")
    if not data.startswith(SIGNATURES[ext]):
        raise HTTPException(status_code=422, detail="the file content does not match its type")
    folder = upload_dir() / rid
    folder.mkdir(parents=True, exist_ok=True)
    stored = folder / f"{uuid.uuid4().hex}{ext}"  # never the user's file name on disk
    stored.write_bytes(data)
    doc_id = flow.add_document(rid, label, _safe_name(file.filename), str(stored), file.content_type, len(data),
                               hashlib.sha256(data).hexdigest(), user["name"])
    return {"id": doc_id, "label": label, "filename": _safe_name(file.filename), "size": len(data)}


@router.get("/documents/{doc_id}/download")
def download(doc_id: int, user=Depends(current_user)):
    d = flow.get_document(doc_id)
    r = db.get_request(d["request_id"]) if d else None
    if not d or (not is_staff(user) and r["user_id"] != user["id"]):
        raise HTTPException(status_code=404, detail="document not found")
    path = Path(d["stored_path"])
    if not path.is_file():
        raise HTTPException(status_code=404, detail="document file is missing")
    return FileResponse(path, filename=d["filename"], media_type="application/octet-stream",
                        headers={"X-Content-Type-Options": "nosniff"})


@router.post("/tasks/{task_id}/submit")
def submit_task(task_id: int, user=Depends(REQUESTER)):
    """The requester finishes their own step (for example the form) once every required file is uploaded."""
    t = flow.get_task(task_id)
    if not t:
        raise HTTPException(status_code=404, detail="task not found")
    _own_request(t["request_id"], user)
    if t["actor"] not in flow.REQUESTER_ACTORS:
        raise HTTPException(status_code=403, detail="this step is done by someone else")
    have = {d["label"] for d in flow.list_documents(t["request_id"])}
    missing = [i for i in t["inputs"] if i not in have]
    if missing:
        raise HTTPException(status_code=409, detail="upload these first: " + ", ".join(missing))
    if not flow.complete(task_id, user["name"], True):
        raise HTTPException(status_code=409, detail="this step is not waiting for you")
    return {"ok": True}


@router.get("/inbox")
def inbox(user=Depends(APPROVER)):
    out = []
    for t in flow.inbox(user["role"]):
        t["documents"] = flow.list_documents(t["request_id"])
        out.append(t)
    return out


@router.post("/tasks/{task_id}/decide")
def decide_task(task_id: int, body: TaskDecisionIn, user=Depends(APPROVER)):
    t = flow.get_task(task_id)
    if not t or t["actor"] != user["role"]:
        raise HTTPException(status_code=404, detail="task not found")  # not yours: same answer as missing
    approved = body.decision == "approve"
    if not approved and len(body.note.strip()) < 3:
        raise HTTPException(status_code=422, detail="please give a reason when rejecting")
    if not flow.complete(task_id, user["name"], approved, body.note.strip() or None):
        raise HTTPException(status_code=409, detail="this step is not waiting for a decision")
    return {"ok": True}
