"""Tiny SQLite storage (stdlib only). Every round of every request is kept as an audit trail."""
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS requests (
  id TEXT PRIMARY KEY, text TEXT NOT NULL, service TEXT, status TEXT NOT NULL,
  rounds_used INTEGER DEFAULT 0, workflow TEXT, reason TEXT,
  created_at TEXT NOT NULL, finished_at TEXT,
  requester TEXT, decision TEXT, decision_note TEXT, decided_by TEXT, decided_at TEXT);
CREATE TABLE IF NOT EXISTS rounds (
  id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT NOT NULL, round_no INTEGER NOT NULL,
  raw TEXT, draft TEXT, violations TEXT NOT NULL);
"""


def db_path():
    return os.getenv("DB_PATH", "data/app.db")


NEW_COLUMNS = ["requester", "decision", "decision_note", "decided_by", "decided_at"]


def _migrate(con):
    """Older databases (v0.2) lack the officer/requester columns; add them in place."""
    have = {r["name"] for r in con.execute("PRAGMA table_info(requests)")}
    for col in NEW_COLUMNS:
        if col not in have:
            con.execute(f"ALTER TABLE requests ADD COLUMN {col} TEXT")


@contextmanager
def connect():
    path = db_path()
    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    _migrate(con)
    try:
        yield con
        con.commit()
    finally:
        con.close()


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_request(text, service, requester=None):
    rid = "rq_" + uuid.uuid4().hex[:12]
    with connect() as c:
        c.execute("INSERT INTO requests(id,text,service,status,created_at,requester) VALUES (?,?,?,?,?,?)",
                  (rid, text, service, "queued", _now(), requester))
    return rid


def set_status(rid, status):
    with connect() as c:
        c.execute("UPDATE requests SET status=? WHERE id=?", (status, rid))


def add_round(rid, rnd):
    with connect() as c:
        c.execute("INSERT INTO rounds(request_id,round_no,raw,draft,violations) VALUES (?,?,?,?,?)",
                  (rid, rnd.n, rnd.raw, rnd.workflow.model_dump_json() if rnd.workflow else None,
                   json.dumps([v.model_dump() for v in rnd.violations])))


def finish(rid, status, workflow, reason, rounds_used, service=None):
    with connect() as c:
        c.execute("UPDATE requests SET status=?, workflow=?, reason=?, rounds_used=?, finished_at=?, "
                  "service=COALESCE(?, service) WHERE id=?",
                  (status, json.dumps(workflow) if workflow else None, reason, rounds_used, _now(), service, rid))


def get_request(rid):
    with connect() as c:
        row = c.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
    return dict(row) if row else None


def get_rounds(rid):
    with connect() as c:
        rows = c.execute("SELECT * FROM rounds WHERE request_id=? ORDER BY round_no", (rid,)).fetchall()
    return [dict(r) for r in rows]


# ---- officer console -------------------------------------------------------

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


def list_requests(bucket="all", q=None, requester=None, limit=100):
    if bucket not in BUCKETS:
        raise ValueError(f"unknown bucket {bucket}")
    sql, args = f"SELECT * FROM requests WHERE {BUCKETS[bucket]}", []
    if q:
        sql += " AND (id LIKE ? OR text LIKE ? OR requester LIKE ?)"
        args += [f"%{q}%"] * 3
    if requester:
        sql += " AND requester=?"
        args.append(requester)
    sql += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
    args.append(int(limit))
    with connect() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def stats():
    with connect() as c:
        out = {"total": c.execute("SELECT COUNT(*) FROM requests").fetchone()[0]}
        for name in ("verified", "pending", "referred", "resolved"):
            out[name] = c.execute(f"SELECT COUNT(*) FROM requests WHERE {BUCKETS[name]}").fetchone()[0]
    return out


def decide(rid, decision, note, by):
    with connect() as c:
        c.execute("UPDATE requests SET decision=?, decision_note=?, decided_by=?, decided_at=? WHERE id=?",
                  (decision, note, by, _now(), rid))


def last_draft(rid):
    """The most recent parsed workflow the LLM produced (valid or not), or None."""
    for r in reversed(get_rounds(rid)):
        if r["draft"]:
            return json.loads(r["draft"])
    return None
