"""Requests, rounds and events (the core audit trail). Uses SQLAlchemy so it runs on PostgreSQL and SQLite."""
import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import text

from .database import connect, database_label


def db_path():  # kept for the seed script's message
    return database_label()


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _one(con, sql, **p):
    row = con.execute(text(sql), p).mappings().first()
    return dict(row) if row else None


def _all(con, sql, **p):
    return [dict(r) for r in con.execute(text(sql), p).mappings().all()]


def create_request(text_, service, requester=None, user_id=None, booking=None):
    rid = "rq_" + uuid.uuid4().hex[:12]
    with connect() as c:
        c.execute(text("INSERT INTO requests(id,text,service,status,created_at,requester,user_id,booking) "
                       "VALUES (:id,:t,:s,'queued',:now,:r,:u,:b)"),
                  dict(id=rid, t=text_, s=service, now=_now(), r=requester, u=user_id, b=json.dumps(booking) if booking else None))
    log_event(rid, requester or "student", "Request submitted")
    return rid


def set_status(rid, status):
    with connect() as c:
        c.execute(text("UPDATE requests SET status=:s WHERE id=:id"), dict(s=status, id=rid))


def add_round(rid, rnd):
    with connect() as c:
        c.execute(text("INSERT INTO rounds(request_id,round_no,raw,draft,violations) VALUES (:id,:n,:raw,:d,:v)"),
                  dict(id=rid, n=rnd.n, raw=rnd.raw, d=rnd.workflow.model_dump_json() if rnd.workflow else None,
                       v=json.dumps([v.model_dump() for v in rnd.violations])))


def finish(rid, status, workflow, reason, rounds_used, service=None, policy_version=None):
    with connect() as c:
        c.execute(text("UPDATE requests SET status=:s, workflow=:w, reason=:r, rounds_used=:n, finished_at=:now, "
                       "service=COALESCE(:svc, service), policy_version=COALESCE(:pv, policy_version) WHERE id=:id"),
                  dict(s=status, w=json.dumps(workflow) if workflow else None, r=reason, n=rounds_used,
                       now=_now(), svc=service, pv=policy_version, id=rid))


def get_request(rid):
    with connect() as c:
        return _one(c, "SELECT * FROM requests WHERE id=:id", id=rid)


def get_rounds(rid):
    with connect() as c:
        return _all(c, "SELECT * FROM rounds WHERE request_id=:id ORDER BY round_no", id=rid)


def set_stage(rid, stage):
    with connect() as c:
        c.execute(text("UPDATE requests SET stage=:s WHERE id=:id"), dict(s=stage, id=rid))


# ---- events (timeline + audit) ----------------------------------------------------------------
def log_event(rid, actor, event):
    with connect() as c:
        c.execute(text("INSERT INTO events(request_id,ts,actor,event) VALUES (:id,:ts,:a,:e)"),
                  dict(id=rid, ts=_now(), a=actor, e=event))


def get_events(rid):
    with connect() as c:
        return _all(c, "SELECT ts, actor, event FROM events WHERE request_id=:id ORDER BY id", id=rid)


# ---- officer console ----------------------------------------------------------------------------
# bucket -> SQL condition. "referred" also holds crashed requests: both need a human.
BUCKETS = {
    "verified": "(status='released' OR (status='referred' AND decision='approved'))",
    "pending": "status IN ('queued','running')",
    "referred": "(status IN ('referred','failed') AND decision IS NULL)",
    "resolved": "decision='resolved'",
    "all": "1=1",
}


def display_status(row):
    """The status a person sees. A raw 'referred' row becomes approved/resolved once an officer decided."""
    if row["status"] in ("referred", "failed") and row.get("decision") == "approved":
        return "officer_approved"
    if row["status"] in ("referred", "failed") and row.get("decision") == "resolved":
        return "resolved"
    return row["status"]


def list_requests(bucket="all", q=None, requester=None, user_id=None, limit=100):
    if bucket not in BUCKETS:
        raise ValueError(f"unknown bucket {bucket}")
    sql, args = f"SELECT * FROM requests WHERE {BUCKETS[bucket]}", {}
    if q:
        sql += " AND (lower(id) LIKE :q OR lower(text) LIKE :q OR lower(COALESCE(requester,'')) LIKE :q)"
        args["q"] = f"%{q.lower()}%"
    if requester:
        sql += " AND requester=:requester"
        args["requester"] = requester
    if user_id is not None:
        sql += " AND user_id=:uid"
        args["uid"] = user_id
    sql += " ORDER BY created_at DESC, id DESC LIMIT :lim"
    args["lim"] = int(limit)
    with connect() as c:
        return _all(c, sql, **args)


def stats():
    with connect() as c:
        out = {"total": c.execute(text("SELECT COUNT(*) FROM requests")).scalar()}
        for name in ("verified", "pending", "referred", "resolved"):
            out[name] = c.execute(text(f"SELECT COUNT(*) FROM requests WHERE {BUCKETS[name]}")).scalar()
    return out


def decide(rid, decision, note, by):
    with connect() as c:
        c.execute(text("UPDATE requests SET decision=:d, decision_note=:n, decided_by=:b, decided_at=:now WHERE id=:id"),
                  dict(d=decision, n=note, b=by, now=_now(), id=rid))
    log_event(rid, by, f"Officer {decision}: {note}")


def last_draft(rid):
    """The most recent parsed workflow the LLM produced (valid or not), or None."""
    for r in reversed(get_rounds(rid)):
        if r["draft"]:
            return json.loads(r["draft"])
    return None


# ---- deleting ---------------------------------------------------------------------------------
def delete_request(rid):
    """Remove a request and everything that hangs off it. Returns the stored file paths so the caller can
    delete the files from disk (they are not in the database)."""
    with connect() as c:
        paths = [r[0] for r in c.execute(text("SELECT stored_path FROM documents WHERE request_id=:id"), {"id": rid}).all()]
        for bid in [r[0] for r in c.execute(text("SELECT id FROM bookings WHERE request_id=:id"), {"id": rid}).all()]:
            c.execute(text("DELETE FROM booking_slots WHERE booking_id=:b"), {"b": bid})
        for table in ("documents", "tasks", "rounds", "events", "bookings"):
            c.execute(text(f"DELETE FROM {table} WHERE request_id=:id"), {"id": rid})
        c.execute(text("DELETE FROM requests WHERE id=:id"), {"id": rid})
    return paths


def request_ids_of_user(user_id):
    with connect() as c:
        return [r[0] for r in c.execute(text("SELECT id FROM requests WHERE user_id=:u"), {"u": user_id}).all()]
