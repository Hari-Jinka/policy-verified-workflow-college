"""Versioned policy rules and announcements. The verifier reads the ACTIVE version from here, so a published
change takes effect on the very next request, with no restart and no code change."""
import json
from datetime import datetime, timezone

from sqlalchemy import text

from src.verifier.engine import ROOT, load_yaml
from .database import connect


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row(r):
    d = dict(r)
    d["rules"] = json.loads(d["rules"])
    return d


def add_announcement(kind, title, body="", by=None, con=None):
    sql = text("INSERT INTO announcements(kind,title,body,created_by,created_at) VALUES (:k,:t,:b,:by,:now)")
    args = dict(k=kind, t=title, b=body, by=by, now=_now())
    if con is not None:
        con.execute(sql, args)
    else:
        with connect() as c:
            c.execute(sql, args)


def list_announcements(limit=20):
    with connect() as c:
        rows = c.execute(text("SELECT * FROM announcements ORDER BY id DESC LIMIT :n"), {"n": limit}).mappings().all()
    return [dict(r) for r in rows]


def sync_from_yaml():
    """Import rules/*.yaml as version 1 for any service that has no policy yet. Safe to call repeatedly."""
    made = []
    for f in sorted((ROOT / "rules").glob("*.yaml")):
        data = load_yaml(f)
        service = data["service"]
        with connect() as c:
            if c.execute(text("SELECT 1 FROM policies WHERE service=:s"), {"s": service}).first():
                continue
            c.execute(text("INSERT INTO policies(service,version,label,rules,status,note,created_by,created_at) "
                           "VALUES (:s,1,:l,:r,'active','Imported from rules file',:by,:now)"),
                      dict(s=service, l=str(data.get("version", "")), r=json.dumps(data["rules"]), by="system", now=_now()))
        made.append(service)
    return made


def active(service):
    with connect() as c:
        r = c.execute(text("SELECT * FROM policies WHERE service=:s AND status='active'"), {"s": service}).mappings().first()
    return _row(r) if r else None


def get_version(service, version):
    with connect() as c:
        r = c.execute(text("SELECT * FROM policies WHERE service=:s AND version=:v"), dict(s=service, v=version)).mappings().first()
    return _row(r) if r else None


def active_rules(service):
    """Provider for the verifier. None means 'no database policy; fall back to the YAML file'."""
    p = active(service)  # a database error propagates on purpose: never guess a verdict
    return p["rules"] if p else None


def list_active():
    with connect() as c:
        rows = c.execute(text("SELECT * FROM policies WHERE status='active' ORDER BY service")).mappings().all()
    return [_row(r) for r in rows]


def history(service):
    with connect() as c:
        rows = c.execute(text("SELECT * FROM policies WHERE service=:s ORDER BY version DESC"), {"s": service}).mappings().all()
    return [_row(r) for r in rows]


def publish(service, rules, note, by, label=None):
    """New version becomes active; the previous one is archived. Announces the change."""
    with connect() as c:
        top = c.execute(text("SELECT COALESCE(MAX(version),0) FROM policies WHERE service=:s"), {"s": service}).scalar()
        c.execute(text("UPDATE policies SET status='archived' WHERE service=:s AND status='active'"), {"s": service})
        c.execute(text("INSERT INTO policies(service,version,label,rules,status,note,created_by,created_at) "
                       "VALUES (:s,:v,:l,:r,'active',:n,:by,:now)"),
                  dict(s=service, v=top + 1, l=label or f"v{top + 1}", r=json.dumps(rules), n=note, by=by, now=_now()))
        add_announcement("policy", f"Rules updated: {service} (version {top + 1})", note or "", by, con=c)
    return active(service)


def activate(policy_id, by):
    """Roll back (or forward) to an existing version."""
    with connect() as c:
        row = c.execute(text("SELECT * FROM policies WHERE id=:i"), {"i": policy_id}).mappings().first()
        if not row:
            return None
        c.execute(text("UPDATE policies SET status='archived' WHERE service=:s AND status='active'"), {"s": row["service"]})
        c.execute(text("UPDATE policies SET status='active' WHERE id=:i"), {"i": policy_id})
        add_announcement("policy", f"Rules restored: {row['service']} (version {row['version']})", "", by, con=c)
    return active(row["service"])
