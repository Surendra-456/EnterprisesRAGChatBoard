from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import record_audit
from app.config import Settings, get_settings
from app.database import get_db
from app.models import User
from app.schemas import CreateUserRequest, LoginRequest, LoginResponse, Principal
from app.security import hash_password, issue_access_token, require_roles, verify_password

router = APIRouter(prefix="/api/auth", tags=["authentication"])
_DUMMY_PASSWORD_HASH = hash_password("not-a-real-user-password")


@router.post("/login", response_model=LoginResponse)
def login(
    request: LoginRequest,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    user = db.scalar(select(User).where(User.username == request.username, User.is_active.is_(True)))
    stored_hash = user.password_hash if user is not None else _DUMMY_PASSWORD_HASH
    valid_password = verify_password(request.password, stored_hash)
    if user is None or not valid_password:
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = issue_access_token(user, settings)
    record_audit(db, Principal(subject=user.id, tenant_id=user.tenant_id, roles=set(user.roles.split(","))), "auth.login")
    return LoginResponse(
        access_token=token,
        expires_in=settings.jwt_expiry_minutes * 60,
        username=user.username,
        roles=[role for role in user.roles.split(",") if role],
    )


@router.post("/users", status_code=201)
def create_user(
    request: CreateUserRequest,
    principal: Principal = Depends(require_roles(get_settings().parse_roles(get_settings().admin_roles))),
    db: Session = Depends(get_db),
):
    if db.scalar(select(User.id).where(User.username == request.username)) is not None:
        raise HTTPException(status_code=409, detail="Username already exists")
    user = User(
        username=request.username,
        password_hash=hash_password(request.password),
        tenant_id=principal.tenant_id,
        roles=",".join(sorted(request.roles)),
    )
    db.add(user)
    db.commit()
    record_audit(db, principal, "user.create", user.id)
    return {"id": user.id, "username": user.username, "roles": sorted(request.roles)}
