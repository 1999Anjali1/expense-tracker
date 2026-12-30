"""Headers that tell the browser what the page may do, and the check of the secret key."""
import pytest

from app import security
from app.config import DEV_SECRET_KEY, Settings
from app.security_headers import content_security_policy
from app.services import user_service

POSTGRES = "postgresql://u:p@host/db"


def test_every_answer_has_the_headers(client, anon_client):
    for answer in (client.get("/api/expenses"), anon_client.get("/api/expenses")):   # 200 and 401
        assert answer.headers["x-content-type-options"] == "nosniff"
        assert answer.headers["x-frame-options"] == "DENY"
        assert "frame-ancestors 'none'" in answer.headers["content-security-policy"]


def test_api_docs_may_load_their_own_code(anon_client):
    answer = anon_client.get("/docs")
    assert answer.status_code == 200
    assert "content-security-policy" not in answer.headers
    assert answer.headers["x-frame-options"] == "DENY"


def test_only_the_known_inline_script_is_allowed(tmp_path):
    index = tmp_path / "index.html"
    index.write_text("<script>alert(1)</script><script src='main.js'></script>")
    policy = content_security_policy(index)
    # echo -n 'alert(1)' | openssl dgst -sha256 -binary | base64
    assert "script-src 'self' 'sha256-bhHHL3z2vDgxUt0W3dWQOrprscmda2Y5pLsLg4GF+pI=';" in policy
    assert content_security_policy(tmp_path / "missing.html").count("sha256") == 0


@pytest.mark.parametrize("key", [DEV_SECRET_KEY, "change-me", "short"])
def test_the_server_refuses_a_weak_secret_key(key):
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        Settings(database_url=POSTGRES, secret_key=key).check_for_production()
    Settings(database_url="sqlite://", secret_key=key).check_for_production()     # own computer
    Settings(database_url=POSTGRES, secret_key="x" * 32).check_for_production()


def test_an_unknown_email_costs_the_same_work(db_session, monkeypatch):
    checked = []
    monkeypatch.setattr(user_service, "verify_password",
                        lambda _, hashed: checked.append(hashed) or False)
    assert user_service.authenticate(db_session, "nobody@example.com", "guess") is None
    assert checked == [security.NOBODY]
