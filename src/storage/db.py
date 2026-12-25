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
  created_at TEXT NOT NULL, finished_at TEXT);
CREATE TABLE IF NOT EXISTS rounds (
  id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT NOT NULL, round_no INTEGER NOT NULL,
  raw TEXT, draft TEXT, violations TEXT NOT NULL);
"""


def db_path():
    return os.getenv("DB_PATH", "data/app.db")


@contextmanager
def connect():
    path = db_path()
    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    try:
        yield con
        con.commit()
    finally:
        con.close()


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_request(text, service):
    rid = "rq_" + uuid.uuid4().hex[:12]
    with connect() as c:
        c.execute("INSERT INTO requests(id,text,service,status,created_at) VALUES (?,?,?,?,?)",
                  (rid, text, service, "queued", _now()))
    return rid


def set_status(rid, status):
    with connect() as c:
        c.execute("UPDATE requests SET status=? WHERE id=?", (status, rid))


def add_round(rid, rnd):
    with connect() as c:
        c.execute("INSERT INTO rounds(request_id,round_no,raw,draft,violations) VALUES (?,?,?,?,?)",
                  (rid, rnd.n, rnd.raw, rnd.workflow.model_dump_json() if rnd.workflow else None,
                   json.dumps([v.model_dump() for v in rnd.violations])))


def finish(rid, status, workflow, reason, rounds_used):
    with connect() as c:
        c.execute("UPDATE requests SET status=?, workflow=?, reason=?, rounds_used=?, finished_at=? WHERE id=?",
                  (status, json.dumps(workflow) if workflow else None, reason, rounds_used, _now(), rid))


def get_request(rid):
    with connect() as c:
        row = c.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
    return dict(row) if row else None


def get_rounds(rid):
    with connect() as c:
        rows = c.execute("SELECT * FROM rounds WHERE request_id=? ORDER BY round_no", (rid,)).fetchall()
    return [dict(r) for r in rows]
