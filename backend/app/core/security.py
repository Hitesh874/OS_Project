"""
AI-OS Doctor - Security, Authorization & Key Verification
Handles password hashing (bcrypt), JWT access tokens (HS256), device API keys,
and multi-tenant user authentication dependencies.
"""

import hashlib
import secrets
import datetime
from typing import Optional, Dict, Any
from fastapi import Header, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
import bcrypt
from jose import jwt, JWTError
from sqlalchemy.orm import Session
from sqlalchemy import select

from .config import settings
from backend.app.database.session import get_db
from backend.app.models.user import User
from backend.app.models.device import Device

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/login", auto_error=False)


# -------------------------------------------------------------
# Password Cryptography (Native Bcrypt)
# -------------------------------------------------------------
def hash_password(password: str) -> str:
    """Hashes a plaintext password using native bcrypt."""
    pwd_bytes = password[:72].encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plaintext password against its bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password[:72].encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


# -------------------------------------------------------------
# JWT Access Tokens
# -------------------------------------------------------------
def create_access_token(data: Dict[str, Any], expires_delta: Optional[datetime.timedelta] = None) -> str:
    """Generates a signed JWT access token with an expiration timestamp."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.datetime.now(datetime.timezone.utc) + expires_delta
    else:
        expire = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
    to_encode.update({"exp": expire, "iat": datetime.datetime.now(datetime.timezone.utc)})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm="HS256")


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decodes and validates a signed JWT access token."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        return payload
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials or token expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """FastAPI dependency resolving the authenticated User from the Bearer JWT."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided in Authorization header.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(token)
    user_id: str = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token claims missing subject identifier.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account matching token does not exist.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


# -------------------------------------------------------------
# Device API Key Cryptography & Ingestion Gatekeeper
# -------------------------------------------------------------
def generate_device_api_key() -> str:
    """Generates a high-entropy 256-bit URL-safe API key for agent authentication."""
    return f"aios_live_{secrets.token_urlsafe(32)}"


def hash_api_key(api_key: str) -> str:
    """Computes a SHA-256 cryptographic digest of a plaintext API key."""
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


def verify_agent_api_key(
    x_device_key: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> str:
    """
    Validates agent ingestion authentication.
    Accepts the global master AGENT_INGESTION_KEY or any enrolled device's API key.
    """
    if not x_device_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing 'X-Device-Key' authentication header in request.",
            headers={"WWW-Authenticate": "ApiKey"},
        )

    # 1. Master developer/testing key bypass
    if x_device_key == settings.AGENT_INGESTION_KEY:
        return x_device_key

    # 2. Check enrolled device database keys
    key_hash = hash_api_key(x_device_key)
    enrolled_device = db.execute(select(Device).where(Device.api_key_hash == key_hash)).scalar_one_or_none()
    if enrolled_device:
        return x_device_key

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid 'X-Device-Key' token provided.",
        headers={"WWW-Authenticate": "ApiKey"},
    )
