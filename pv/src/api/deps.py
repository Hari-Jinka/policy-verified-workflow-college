from fastapi import Depends, Header, HTTPException

from src.storage import users


def current_user(authorization: str | None = Header(default=None)):
    token = authorization[7:].strip() if authorization and authorization.lower().startswith("bearer ") else None
    user = users.user_for_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="please log in")
    return user


def require_roles(*roles):
    def dep(user=Depends(current_user)):
        if not set(user["roles"]) & set(roles):
            raise HTTPException(status_code=403, detail="your role cannot do this")
        return user
    return dep


def is_staff(user):
    return bool(set(user["roles"]) - users.REQUESTER_ROLES)
