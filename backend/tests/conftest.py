"""Shared test setup: a fresh in-memory database for every test, and logged-in clients."""
from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

PASSWORD = "secret-pass-123"


@pytest.fixture
def anon_client() -> Iterator[TestClient]:
    """A client that is NOT logged in, using a fresh in-memory database."""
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
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()                                     # close the test database


@pytest.fixture
def login_as(anon_client: TestClient) -> Callable[[str], TestClient]:
    """Register a user and return a new client that sends that user's token."""
    def _login(email: str) -> TestClient:
        anon_client.post("/api/auth/register", json={"email": email, "password": PASSWORD})
        token = anon_client.post(
            "/api/auth/login", data={"username": email, "password": PASSWORD}
        ).json()["access_token"]
        return TestClient(app, headers={"Authorization": f"Bearer {token}"})
    return _login


@pytest.fixture
def client(login_as: Callable[[str], TestClient]) -> TestClient:
    """A client logged in as anjali@example.com (used by most tests)."""
    return login_as("anjali@example.com")
