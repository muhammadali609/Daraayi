import os

# Must be set before any app module is imported, since app.config uses lru_cache.
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-key-not-for-production-use")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ.setdefault("EMAIL_ENABLED", "false")

from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.main import app
from app.models import Base  # noqa: F401 — registers all ORM models with Base.metadata

_TEST_ENGINE = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@event.listens_for(_TEST_ENGINE, "connect")
def _enable_sqlite_fk(dbapi_conn, _record):
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


_TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_TEST_ENGINE)


def _seed_categories(session: Session) -> None:
    from app.models.category import (
        EXPENSE_CATEGORIES,
        INCOME_CATEGORIES,
        TRANSFER_EXPENSE_CATEGORY,
        TRANSFER_INCOME_CATEGORY,
        Category,
    )
    import uuid as _uuid

    _transfer_names = {TRANSFER_EXPENSE_CATEGORY, TRANSFER_INCOME_CATEGORY}
    for name in EXPENSE_CATEGORIES + [TRANSFER_EXPENSE_CATEGORY]:
        session.add(
            Category(
                id=_uuid.uuid4(),
                name=name,
                type="expense",
                is_system=True,
                is_transfer_category=(name in _transfer_names),
            )
        )
    for name in INCOME_CATEGORIES + [TRANSFER_INCOME_CATEGORY]:
        session.add(
            Category(
                id=_uuid.uuid4(),
                name=name,
                type="income",
                is_system=True,
                is_transfer_category=(name in _transfer_names),
            )
        )
    session.commit()


@pytest.fixture(scope="function")
def db_session() -> Generator[Session, None, None]:
    Base.metadata.drop_all(bind=_TEST_ENGINE)
    Base.metadata.create_all(bind=_TEST_ENGINE)
    session = _TestingSessionLocal()
    _seed_categories(session)
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture(scope="function")
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Shared helper fixtures
# ---------------------------------------------------------------------------

_EMAIL = "user@example.com"
_PASSWORD = "SecureP@ss1"


@pytest.fixture(scope="function")
def registered_user(client: TestClient) -> dict:
    """Registers a user and returns the JSON response body."""
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": _EMAIL, "password": _PASSWORD},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.fixture(scope="function")
def verified_user(client: TestClient, db_session: Session, registered_user: dict):
    """Registers a user and directly marks their email as verified."""
    from app.models.user import User

    user = db_session.query(User).filter(User.email == _EMAIL).first()
    assert user is not None
    user.is_email_verified = True
    user.email_verification_token_hash = None
    user.email_verification_expires_at = None
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture(scope="function")
def auth_headers(client: TestClient, verified_user) -> dict:
    """Logs in a verified user and returns Authorization headers."""
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": _EMAIL, "password": _PASSWORD},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="function")
def logged_in_client(client: TestClient, verified_user) -> TestClient:
    """Logs in a verified user; the client's cookie jar now holds the refresh token."""
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": _EMAIL, "password": _PASSWORD},
    )
    assert resp.status_code == 200, resp.text
    return client
