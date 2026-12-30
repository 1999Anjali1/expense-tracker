"""Shared test setup: a fresh database for every test, and logged-in clients.

By default the tests use an in-memory SQLite database.
Set TEST_DATABASE_URL to run them on PostgreSQL instead (CI does both).
"""
import os
from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.routers import auth, household

PASSWORD = "secret-pass-123"
# HTTPS like production, so the "Secure" refresh cookie is sent back by the test client.
BASE_URL = "https://testserver"


@pytest.fixture
def anon_client() -> Iterator[TestClient]:
    """A client that is NOT logged in, using a fresh, empty database."""
    test_url = os.environ.get("TEST_DATABASE_URL")
    if test_url:
        engine = create_engine(test_url)               # e.g. PostgreSQL in CI
        Base.metadata.drop_all(engine)
    else:
        engine = create_engine(
            "sqlite://",                                # in memory: nothing is written to disk
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,                       # keep one connection so the data stays
        )
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)

    def override_get_db() -> Iterator[Session]:
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db   # use the test database instead
    yield TestClient(app, base_url=BASE_URL)
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()                                     # close the test database


@pytest.fixture
def login_as(anon_client: TestClient) -> Callable[[str], TestClient]:
    """Register a user and return a new client that sends that user's token."""
    def _login(email: str) -> TestClient:
        anon_client.post("/api/auth/register", json={"email": email, "password": PASSWORD})
        token = anon_client.post(
            "/api/auth/login", data={"username": email, "password": PASSWORD}
        ).json()["access_token"]
        return TestClient(app, base_url=BASE_URL, headers={"Authorization": f"Bearer {token}"})
    return _login


@pytest.fixture
def client(login_as: Callable[[str], TestClient]) -> TestClient:
    """A client logged in as anjali@example.com (used by most tests)."""
    return login_as("anjali@example.com")


@pytest.fixture
def db_session(anon_client: TestClient) -> Iterator[Session]:
    """A session on the same test database, to look at or change rows directly."""
    db = next(app.dependency_overrides[get_db]())
    yield db
    db.close()


@pytest.fixture(autouse=True)
def fresh_email_limits() -> None:
    """Every test has a new database, where user ids start at 1 again."""
    auth.test_emails.reset()
    household.invite_emails.reset()
