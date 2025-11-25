from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, Header, HTTPException
from passlib.context import CryptContext
from sqlalchemy import text

from .config import get_settings
from .db import get_session
from .models import User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
settings = get_settings()


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(subject: str, role: str, expires_minutes: int | None = None) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes or settings.access_token_exp_minutes)
    payload = {"sub": subject, "role": role, "exp": expires}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def get_user(username: str) -> Optional[User]:
    with get_session() as session:
        row = session.execute(
            text("SELECT id, username, password_hash, role FROM admin_users WHERE username = :username"),
            {"username": username},
        ).mappings().first()
        if not row:
            return None
        return User(id=row["id"], username=row["username"], role=row["role"])


def get_user_with_hash(username: str):
    with get_session() as session:
        row = session.execute(
            text("SELECT id, username, password_hash, role FROM admin_users WHERE username = :username"),
            {"username": username},
        ).mappings().first()
        return row


def current_user(authorization: str = Header(...)) -> User:
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    token = authorization.split()[1]
    try:
        data = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="invalid token")
    user = get_user(data.get("sub"))
    if not user:
        raise HTTPException(status_code=401, detail="user not found")
    return user


def require_role(min_role: str):
    def _enforce(user: User = Depends(current_user)) -> User:
        hierarchy = {"viewer": 0, "analyst": 1, "admin": 2}
        if hierarchy.get(user.role, 0) < hierarchy.get(min_role, 0):
            raise HTTPException(status_code=403, detail="insufficient privileges")
        return user

    return _enforce
