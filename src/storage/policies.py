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
    """Make the rules files and the database agree, without ever overwriting a person's work.
    - a service with no policy yet: the file is imported as version 1;
    - a service whose active version was imported from a file (created_by 'system') and whose file now carries a
      different version label: the file is published as a new version, and the old one stays in the history;
    - a service whose active version was published by an administrator is left alone.
    Safe to call repeatedly. Returns the services that changed."""
    made = []
    for f in sorted((ROOT / "rules").glob("*.yaml")):
        data = load_yaml(f)
        service, label = data["service"], str(data.get("version", ""))
        cur = active(service)
        if cur is None:
            with connect() as c:
                if c.execute(text("SELECT 1 FROM policies WHERE service=:s AND status IN ('active','archived')"), {"s": service}).first():
                    continue  # versions exist but none is active (an administrator's choice): do not touch
                c.execute(text("INSERT INTO policies(service,version,label,rules,status,note,created_by,created_at) "
                               "VALUES (:s,1,:l,:r,'active','Imported from rules file',:by,:now)"),
                          dict(s=service, l=label, r=json.dumps(data["rules"]), by="system", now=_now()))
            made.append(service)
        elif cur["created_by"] == "system" and cur["label"] != label and cur["rules"] != data["rules"]:
            publish(service, data["rules"], f"Updated from rules file (version {label})", "system", label=label)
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
        rows = c.execute(text("SELECT * FROM policies WHERE service=:s AND status IN ('active','archived') ORDER BY version DESC"),
                         {"s": service}).mappings().all()
    return [_row(r) for r in rows]


# ---- drafts extracted from an uploaded policy document (need a reviewer before they take effect) -------
def add_draft(service, rules, note, by, source_file):
    with connect() as c:
        nxt = c.execute(text("SELECT COALESCE(MAX(id),0)+1 FROM policies")).scalar()
        c.execute(text("INSERT INTO policies(service,version,label,rules,status,note,created_by,created_at,source,source_file) "
                       "VALUES (:s,:v,'draft',:r,'draft',:n,:by,:now,'llm',:f)"),  # drafts get a unique negative version
                  dict(s=service, v=-nxt, r=json.dumps(rules), n=note, by=by, now=_now(), f=source_file))
        pid = c.execute(text("SELECT MAX(id) FROM policies")).scalar()
    return get_policy(pid)


def get_policy(policy_id):
    with connect() as c:
        r = c.execute(text("SELECT * FROM policies WHERE id=:i"), {"i": policy_id}).mappings().first()
    return _row(r) if r else None


def list_drafts():
    with connect() as c:
        rows = c.execute(text("SELECT * FROM policies WHERE status='draft' ORDER BY id DESC")).mappings().all()
    return [_row(r) for r in rows]


def close_draft(policy_id, status, by):
    """status: 'rejected' (kept for the record). A published draft is removed; its content is now a real version."""
    with connect() as c:
        if status == "published":
            c.execute(text("DELETE FROM policies WHERE id=:i AND status='draft'"), {"i": policy_id})
        else:
            c.execute(text("UPDATE policies SET status=:s, reviewed_by=:by WHERE id=:i AND status='draft'"),
                      dict(s=status, by=by, i=policy_id))


def publish(service, rules, note, by, label=None, source=None, reviewed_by=None):
    """New version becomes active; the previous one is archived. Announces the change."""
    with connect() as c:
        top = c.execute(text("SELECT COALESCE(MAX(version),0) FROM policies WHERE service=:s AND version>0"), {"s": service}).scalar()
        c.execute(text("UPDATE policies SET status='archived' WHERE service=:s AND status='active'"), {"s": service})
        c.execute(text("INSERT INTO policies(service,version,label,rules,status,note,created_by,created_at,source,reviewed_by) "
                       "VALUES (:s,:v,:l,:r,'active',:n,:by,:now,:src,:rb)"),
                  dict(s=service, v=top + 1, l=label or f"v{top + 1}", r=json.dumps(rules), n=note, by=by, now=_now(),
                       src=source or "manual", rb=reviewed_by))
        add_announcement("policy", f"Rules updated: {service} (version {top + 1})", note or "", by, con=c)
    return active(service)


def activate(policy_id, by):
    """Roll back (or forward) to an existing version."""
    with connect() as c:
        row = c.execute(text("SELECT * FROM policies WHERE id=:i AND status IN ('active','archived')"), {"i": policy_id}).mappings().first()
        if not row:
            return None
        c.execute(text("UPDATE policies SET status='archived' WHERE service=:s AND status='active'"), {"s": row["service"]})
        c.execute(text("UPDATE policies SET status='active' WHERE id=:i"), {"i": policy_id})
        add_announcement("policy", f"Rules restored: {row['service']} (version {row['version']})", "", by, con=c)
    return active(row["service"])
