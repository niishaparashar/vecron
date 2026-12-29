import os
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from jose import jwt, JWTError

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60


def signing_key():
    key = os.getenv("JWT_SECRET_KEY", "")
    if len(key) < 32:
        raise HTTPException(503, "Sign-in is not configured.")
    return key


def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, signing_key(), algorithm=ALGORITHM)


def decode_access_token(token: str):
    try:
        return jwt.decode(token, signing_key(), algorithms=[ALGORITHM])
    except JWTError:
        return None
