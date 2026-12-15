import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import User
from app.schemas import Principal

bearer_scheme = HTTPBearer(auto_error=False)
_PBKDF2_ITERATIONS = 600_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"{salt.hex()}${derived.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        salt_hex, expected_hex = password_hash.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(expected_hex)
    except (ValueError, TypeError):
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return hmac.compare_digest(actual, expected)


def issue_access_token(user: User, settings: Settings) -> str:
    if len(settings.jwt_secret.encode("utf-8")) < 32:
        raise HTTPException(status_code=503, detail="JWT_SECRET must be configured with at least 32 bytes")
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.jwt_expiry_minutes)
    return jwt.encode(
        {
            "sub": user.id,
            "tid": user.tenant_id,
            "username": user.username,
            "roles": [role for role in user.roles.split(",") if role],
            "iat": now,
            "exp": expires,
        },
        settings.jwt_secret,
        algorithm="HS256",
    )


async def authenticated_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> Principal:
    if len(settings.jwt_secret.encode("utf-8")) < 32:
        raise HTTPException(status_code=503, detail="Authentication is not configured")
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        claims = jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=["HS256"],
            options={"require": ["exp", "iat", "sub", "tid", "roles"]},
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.scalar(select(User).where(User.id == claims["sub"], User.is_active.is_(True)))
    if user is None or user.tenant_id != claims["tid"]:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User is inactive or no longer available")
    return Principal(
        subject=user.id,
        tenant_id=user.tenant_id,
        roles={role for role in user.roles.split(",") if role},
    )


def require_roles(required: set[str]):
    async def dependency(principal: Principal = Depends(authenticated_principal)) -> Principal:
        if not principal.roles.intersection(required):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role")
        return principal

    return dependency
