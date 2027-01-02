"""In-app notifications and the append-only audit log."""
from datetime import datetime, timezone

from sqlalchemy import text

from .database import connect


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---- notifications -----------------------------------------------------------------------------
def notify(user_id, title, body="", request_id=None):
    if user_id is None:
        return
    with connect() as c:
        c.execute(text("INSERT INTO notifications(user_id,title,body,request_id,read,created_at) "
                       "VALUES (:u,:t,:b,:r,0,:now)"), dict(u=user_id, t=title[:200], b=body, r=request_id, now=_now()))


def users_with_role(role):
    """Everyone who holds the role, as their main role or an extra one. Only active accounts."""
    with connect() as c:
        rows = c.execute(text("SELECT id FROM users WHERE active=1 AND (role=:r OR id IN "
                              "(SELECT user_id FROM user_roles WHERE role=:r))"), {"r": role}).all()
    return [r[0] for r in rows]


def notify_role(role, title, body="", request_id=None, only_user=None):
    for uid in users_with_role(role):
        if only_user is None or uid == only_user:
            notify(uid, title, body, request_id)


def list_notifications(user_id, limit=50):
    with connect() as c:
        rows = c.execute(text("SELECT * FROM notifications WHERE user_id=:u ORDER BY id DESC LIMIT :n"),
                         {"u": user_id, "n": limit}).mappings().all()
    return [dict(r) for r in rows]


def unread_count(user_id):
    with connect() as c:
        return c.execute(text("SELECT COUNT(*) FROM notifications WHERE user_id=:u AND read=0"), {"u": user_id}).scalar()


def mark_read(user_id, notification_id=None):
    sql = "UPDATE notifications SET read=1 WHERE user_id=:u"
    args = {"u": user_id}
    if notification_id is not None:
        sql += " AND id=:i"
        args["i"] = notification_id
    with connect() as c:
        return c.execute(text(sql), args).rowcount


# ---- audit log -----------------------------------------------------------------------------------
def audit(actor, action, entity=None, entity_id=None, detail=""):
    with connect() as c:
        c.execute(text("INSERT INTO audit_logs(ts,actor,action,entity,entity_id,detail) VALUES (:ts,:a,:ac,:e,:i,:d)"),
                  dict(ts=_now(), a=actor, ac=action, e=entity, i=None if entity_id is None else str(entity_id), d=detail))


def list_audit(limit=200, action=None, entity=None):
    sql, args = "SELECT * FROM audit_logs WHERE 1=1", {"n": limit}
    if action:
        sql += " AND action=:a"
        args["a"] = action
    if entity:
        sql += " AND entity=:e"
        args["e"] = entity
    sql += " ORDER BY id DESC LIMIT :n"
    with connect() as c:
        return [dict(r) for r in c.execute(text(sql), args).mappings().all()]
