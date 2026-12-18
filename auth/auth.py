from datetime import datetime, timedelta, timezone
from pathlib import Path
from jose import JWTError, jwt
from fastapi import HTTPException, Header
from dotenv import load_dotenv
import os
import bcrypt
from passlib.hash import pbkdf2_sha256


load_dotenv(dotenv_path=Path(__file__).resolve().with_name(".env"))

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")
ACCESS_TOKEN_EXPIRE_MINUTES = os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES")


def hash_password(password: str):
    return pbkdf2_sha256.hash(password)


def verify_password(plain_password: str, hashed_password: str):
    if not isinstance(hashed_password, str) or not hashed_password:
        return False

    if hashed_password.startswith(("$2a$", "$2b$", "$2y$", "$2x$")):
        try:
            return bcrypt.checkpw(
                plain_password.encode("utf-8"),
                hashed_password.encode("utf-8"),
            )
        except (ValueError, TypeError):
            return False

    try:
        return pbkdf2_sha256.verify(plain_password, hashed_password)
    except (ValueError, TypeError):
        # Legacy plaintext administrator passwords are handled only by the
        # administrator login migration path, never accepted here.
        return False


def create_access_token(data: dict):
    payload = data.copy()
    payload["exp"] = datetime.now(timezone.utc) + timedelta(minutes=int(ACCESS_TOKEN_EXPIRE_MINUTES))
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Token expired or invalid")


def get_current_user(
    authorization: str | None = Header(default=None, alias="Authorization"),
):
    # JWTs must be sent in the Authorization header, never in query strings
    # where they can leak into browser history, access logs, or referrers.
    if not authorization:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Invalid authentication scheme")
    raw_token = authorization.split(" ", 1)[1]
    if not raw_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return verify_token(raw_token)
