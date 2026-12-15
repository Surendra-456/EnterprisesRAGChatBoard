import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth_routes import router as auth_router
from app.config import Settings, get_settings
from app.database import Base, get_db
from app.models import User
from app.schemas import Principal
from app.security import authenticated_principal, hash_password


@pytest.fixture
def auth_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with test_sessions() as db:
        db.add(
            User(
                username="analyst",
                password_hash=hash_password("a-long-test-password"),
                tenant_id="tenant-test",
                roles="chat.read,chat.write",
            )
        )
        db.commit()

    app = FastAPI()
    app.include_router(auth_router)
    app.dependency_overrides[get_settings] = lambda: Settings(jwt_secret="test-secret-" * 4)

    def override_db():
        with test_sessions() as db:
            yield db

    app.dependency_overrides[get_db] = override_db

    @app.get("/private")
    def private(principal: Principal = Depends(authenticated_principal)):
        return {"subject": principal.subject, "tenant_id": principal.tenant_id}

    try:
        yield TestClient(app)
    finally:
        engine.dispose()


def test_login_issues_token_accepted_by_protected_route(auth_client: TestClient):
    response = auth_client.post(
        "/api/auth/login",
        json={"username": "analyst", "password": "a-long-test-password"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["token_type"] == "bearer"
    protected = auth_client.get(
        "/private",
        headers={"Authorization": f"Bearer {result['access_token']}"},
    )
    assert protected.status_code == 200
    assert protected.json()["tenant_id"] == "tenant-test"


def test_invalid_credentials_and_missing_bearer_token_are_rejected(auth_client: TestClient):
    invalid_login = auth_client.post(
        "/api/auth/login",
        json={"username": "analyst", "password": "incorrect-password"},
    )

    assert invalid_login.status_code == 401
    assert auth_client.get("/private").status_code == 401
