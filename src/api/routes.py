import json
import os

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from src.api.schemas import RequestIn
from src.generator.llm_client import make_client_from_env
from src.loop.orchestrator import run
from src.storage import db
from src.verifier.engine import ROOT, load_yaml

router = APIRouter(prefix="/api/v1")


def get_llm():
    return make_client_from_env()


def process_request(rid, text, service, llm):
    """Runs in the background. Any crash ends as 'failed', never as 'released'."""
    db.set_status(rid, "running")
    try:
        res = run(text, llm, service=service, max_rounds=int(os.getenv("MAX_REPAIR_ROUNDS", "3")),
                  on_round=lambda r: db.add_round(rid, r))
        db.finish(rid, res.status, res.workflow.model_dump() if res.workflow else None, res.reason, len(res.rounds))
    except Exception:
        db.finish(rid, "failed", None, "internal error", 0)


@router.post("/requests", status_code=202)
def submit(body: RequestIn, background: BackgroundTasks, llm=Depends(get_llm)):
    rid = db.create_request(body.text, body.service)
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
    out = {"request_id": r["id"], "status": r["status"], "rounds_used": r["rounds_used"]}
    if r["status"] == "released":
        wf = json.loads(r["workflow"])
        out.update(service=wf["service"], workflow=wf)
    if r["status"] in ("referred", "failed"):
        out["reason"] = r["reason"]
    return out


@router.get("/requests/{rid}/trace")
def trace(rid: str):
    r = _load(rid)
    rounds = [{"round": x["round_no"], "raw": x["raw"], "violations": json.loads(x["violations"])}
              for x in db.get_rounds(rid)]
    return {"request_id": rid, "text": r["text"], "status": r["status"], "rounds": rounds}


@router.get("/services")
def services():
    return load_yaml(ROOT / "catalogue" / "services.yaml")["services"]
