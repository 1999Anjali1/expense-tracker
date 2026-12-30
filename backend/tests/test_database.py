"""The hosted database drops idle connections: the next visitor must not notice."""
from sqlalchemy import text

from app.database import SessionLocal, engine


def test_a_connection_the_database_closed_is_replaced():
    with engine.connect() as connection:
        raw = connection.connection.dbapi_connection
    raw.close()                                  # what the database does after a quiet period
    with SessionLocal() as db:
        assert db.scalar(text("SELECT 1")) == 1
