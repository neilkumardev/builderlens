from __future__ import annotations

import hashlib
import secrets
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as DB

from . import models as m, settings
from .db import get_db

hasher = PasswordHasher()
_DUMMY = hasher.hash("not-a-real-password")
_attempts: dict[str, list[float]] = defaultdict(list)


def throttle(key: str, limit: int = 10, window: int = 300):
    """Per-process limiter for password attempts."""
    now = time.monotonic()
    _attempts[key] = [t for t in _attempts[key] if now - t < window]
    if len(_attempts[key]) >= limit:
        raise HTTPException(429, "Too many attempts. Try again in a few minutes.")
    _attempts[key].append(now)


def check_password(user: m.User | None, password: str) -> bool:
    try:
        hasher.verify(user.password_hash if user else _DUMMY, password)
    except Argon2Error:
        return False
    return user is not None


def web_token(user: m.User) -> str:
    return jwt.encode({"sub": user.id, "v": user.token_version, "exp": datetime.now(timezone.utc) + timedelta(hours=12)},
                      settings.secret("JWT_SECRET"), algorithm="HS256")


def new_api_token() -> tuple[str, str]:
    token = "blt_" + secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _bearer(request: Request) -> str:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Not authenticated")
    return token


def web_user(request: Request, db: DB = Depends(get_db)) -> m.User:
    """Dashboard session only: an upload token cannot read or delete data."""
    try:
        claims = jwt.decode(_bearer(request), settings.secret("JWT_SECRET"), algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired")
    user = db.get(m.User, claims.get("sub"))
    if not user or claims.get("v") != user.token_version:
        raise HTTPException(401, "Session expired")
    return user


def any_user(request: Request, db: DB = Depends(get_db)) -> m.User:
    token = _bearer(request)
    if token.startswith("blt_"):
        user = db.scalar(select(m.User).where(m.User.api_token_hash == hash_token(token)))
        if not user:
            raise HTTPException(401, "Token rejected")
        return user
    return web_user(request, db)
