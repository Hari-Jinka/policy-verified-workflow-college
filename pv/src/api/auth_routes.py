import time

from fastapi import APIRouter, Depends, Header, HTTPException

from src.api.deps import current_user
from src.api.schemas import LoginIn, RegisterIn
from src.storage import users

router = APIRouter(prefix="/api/v1/auth")

_failures = {}  # username -> [timestamps]; in-memory brake against password guessing
MAX_FAILS, WINDOW = 5, 300


def _throttled(username):
    now = time.time()
    recent = [t for t in _failures.get(username, []) if now - t < WINDOW]
    _failures[username] = recent
    return len(recent) >= MAX_FAILS


@router.post("/register", status_code=201)
def register(body: RegisterIn):
    """Open sign-up is for students only. Faculty, approvers and admins are created by an admin."""
    try:
        return users.create_user(body.username, body.name, "student", body.password, body.roll_no)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.post("/login")
def login(body: LoginIn):
    key = body.username.strip().lower()
    if _throttled(key):
        raise HTTPException(status_code=429, detail="too many failed attempts, try again in a few minutes")
    out = users.login(body.username, body.password)
    if not out:
        _failures.setdefault(key, []).append(time.time())
        raise HTTPException(status_code=401, detail="wrong username or password")
    _failures.pop(key, None)
    return {"token": out[0], "user": out[1]}


@router.get("/me")
def me(user=Depends(current_user)):
    return user


@router.post("/logout")
def logout(authorization: str | None = Header(default=None), user=Depends(current_user)):
    users.logout(authorization[7:].strip())
    return {"ok": True}
