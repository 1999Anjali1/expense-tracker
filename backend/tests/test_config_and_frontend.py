"""Tests for database URL handling and serving the Angular app."""
import pytest
from fastapi.testclient import TestClient

from app.config import Settings


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("postgres://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        ("postgresql://u:p@h/db?sslmode=require", "postgresql+psycopg://u:p@h/db?sslmode=require"),
        ("sqlite:///./expenses.db", "sqlite:///./expenses.db"),
    ],
)
def test_database_url_gets_the_psycopg_driver(given, expected):
    assert Settings(database_url=given).database_url == expected


def test_single_page_app(tmp_path, anon_client):
    from app.frontend import SinglePageApp
    from app.main import app

    (tmp_path / "index.html").write_text("<app-root></app-root>")
    (tmp_path / "main.js").write_text("console.log('hi')")
    (tmp_path / "manifest.webmanifest").write_text('{"name": "Smart Expense Tracker"}')
    app.mount("/spa-test", SinglePageApp(directory=tmp_path, html=True))
    client = TestClient(app)

    assert client.get("/spa-test/main.js").text == "console.log('hi')"     # real file
    assert "app-root" in client.get("/spa-test/dashboard").text            # Angular route
    assert client.get("/spa-test/api/nope").status_code == 404             # API stays 404
    manifest = client.get("/spa-test/manifest.webmanifest")                # installable app
    assert manifest.headers["content-type"].startswith("application/manifest+json")
    app.routes.pop()   # remove the test mount again
