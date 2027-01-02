"""Accounts, password hashing and login sessions. Passwords use scrypt; session tokens are stored only as SHA-256 hashes."""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from .database import connect

REQUESTER_ROLES = {"student", "faculty"}
APPROVER_ROLES = {"office", "class_advisor", "hod", "dean", "warden", "lab_incharge"}
ALL_ROLES = REQUESTER_ROLES | APPROVER_ROLES | {"admin"}
OFFICER_ROLES = {"office", "admin"}  # may work the referred-requests console
SESSION_HOURS = 12


def _now():
    return datetime.now(timezone.utc)


def _iso(dt):
    return dt.isoformat(timespec="seconds")


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${salt.hex()}${h.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, h = stored.split("$")
        calc = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(calc.hex(), h)
    except Exception:
        return False


def _public(row):
    return {k: row[k] for k in ("id", "username", "name", "role", "roll_no")} if row else None


def create_user(username, name, role, password, roll_no=None):
    username = username.strip().lower()
    if role not in ALL_ROLES:
        raise ValueError(f"unknown role {role}")
    with connect() as c:
        if c.execute(text("SELECT 1 FROM users WHERE username=:u"), {"u": username}).first():
            raise ValueError("username already taken")
        c.execute(text("INSERT INTO users(username,name,role,password_hash,roll_no,active,created_at) "
                       "VALUES (:u,:n,:r,:p,:roll,1,:now)"),
                  dict(u=username, n=name.strip(), r=role, p=hash_password(password), roll=roll_no, now=_iso(_now())))
        row = c.execute(text("SELECT * FROM users WHERE username=:u"), {"u": username}).mappings().first()
    return _public(row)


def count_users():
    with connect() as c:
        return c.execute(text("SELECT COUNT(*) FROM users")).scalar()


def list_users():
    with connect() as c:
        rows = c.execute(text("SELECT id,username,name,role,roll_no,active,created_at FROM users ORDER BY id")).mappings().all()
    return [dict(r) for r in rows]


def set_active(user_id, active: bool):
    with connect() as c:
        c.execute(text("UPDATE users SET active=:a WHERE id=:id"), dict(a=1 if active else 0, id=user_id))
        if not active:
            c.execute(text("DELETE FROM sessions WHERE user_id=:id"), dict(id=user_id))


def get_user(user_id):
    with connect() as c:
        row = c.execute(text("SELECT id,username,name,role,roll_no,active FROM users WHERE id=:i"), {"i": user_id}).mappings().first()
    return dict(row) if row else None


def count_active_admins():
    with connect() as c:
        return c.execute(text("SELECT COUNT(*) FROM users WHERE role='admin' AND active=1")).scalar()


def delete_user(user_id):
    """Remove the account and its login sessions. Requests the person made are kept unless the caller deletes them."""
    with connect() as c:
        c.execute(text("DELETE FROM sessions WHERE user_id=:i"), {"i": user_id})
        # kept requests no longer belong to any account (a later account may reuse the same id number)
        c.execute(text("UPDATE requests SET user_id=NULL WHERE user_id=:i"), {"i": user_id})
        c.execute(text("DELETE FROM users WHERE id=:i"), {"i": user_id})


def login(username, password):
    """Returns (token, user) or None. The same message for unknown user and wrong password."""
    with connect() as c:
        row = c.execute(text("SELECT * FROM users WHERE username=:u"), {"u": username.strip().lower()}).mappings().first()
    ok = verify_password(password, row["password_hash"]) if row else verify_password(password, "x$1$1$1$00$00")
    if not row or not ok or not row["active"]:
        return None
    token = secrets.token_urlsafe(32)
    now = _now()
    with connect() as c:
        c.execute(text("DELETE FROM sessions WHERE expires_at < :now"), {"now": _iso(now)})
        c.execute(text("INSERT INTO sessions(token_hash,user_id,created_at,expires_at) VALUES (:h,:u,:c,:e)"),
                  dict(h=_hash(token), u=row["id"], c=_iso(now), e=_iso(now + timedelta(hours=SESSION_HOURS))))
    return token, _public(row)


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def user_for_token(token):
    if not token:
        return None
    with connect() as c:
        row = c.execute(text("SELECT u.*, s.expires_at AS exp FROM sessions s JOIN users u ON u.id=s.user_id "
                             "WHERE s.token_hash=:h"), {"h": _hash(token)}).mappings().first()
    if not row or not row["active"] or row["exp"] < _iso(_now()):
        return None
    return _public(row)


def logout(token):
    with connect() as c:
        c.execute(text("DELETE FROM sessions WHERE token_hash=:h"), {"h": _hash(token)})


def bootstrap_admin():
    """First start only: make an admin so someone can log in. The password is printed once to the console."""
    if count_users():
        return None
    username = os.getenv("BOOTSTRAP_ADMIN_USERNAME", "admin")
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD") or secrets.token_urlsafe(9)
    create_user(username, "Administrator", "admin", password)
    return username, password
