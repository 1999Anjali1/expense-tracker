"""Shared test setup: every test gets a fresh, empty in-memory database."""
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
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
