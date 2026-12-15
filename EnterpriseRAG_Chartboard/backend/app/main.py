import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app import models
from app.routes import router
from app.auth_routes import router as auth_router
from app.security import hash_password

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
settings = get_settings()
if settings.app_env == "production" and len(settings.jwt_secret.encode("utf-8")) < 32:
    raise RuntimeError("JWT_SECRET must be configured with at least 32 bytes in production")
if settings.bootstrap_password and len(settings.bootstrap_password) < 12:
    raise RuntimeError("BOOTSTRAP_PASSWORD must contain at least 12 characters")
Base.metadata.create_all(bind=engine)
if settings.bootstrap_username and settings.bootstrap_password:
    from app.models import User

    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.username == settings.bootstrap_username)) is None:
            db.add(
                User(
                    username=settings.bootstrap_username,
                    password_hash=hash_password(settings.bootstrap_password),
                    tenant_id=settings.app_tenant_id,
                    roles=",".join(sorted(settings.parse_roles(settings.bootstrap_roles))),
                )
            )
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                if db.scalar(select(User.id).where(User.username == settings.bootstrap_username)) is None:
                    raise

app = FastAPI(title="Enterprise RAG ChartBot API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(router)
app.include_router(auth_router)


@app.get("/health")
def health():
    return {"status": "ok"}
