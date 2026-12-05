import pytest

from alumni_connect import create_app
from alumni_connect.config import ConfigurationError, load_config


def test_welcome_page_links_to_both_logins(client):
    page = client.get("/").get_data(as_text=True)
    assert "/alumni/login" in page and "/student/login" in page and "/admin/login" in page


def test_role_photos_are_served_locally(client):
    assert "images/alumni.jpg" in client.get("/").get_data(as_text=True)
    for role, photo in (("alumni", "alumni"), ("student", "students"), ("admin", "admin")):
        assert f"images/{photo}.jpg" in client.get(f"/{role}/login").get_data(as_text=True)
        assert client.get(f"/static/images/{photo}.jpg").status_code == 200


def test_unknown_page_is_404(client):
    assert client.get("/no-such-page").status_code == 404


def test_security_headers(client):
    response = client.get("/")
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_missing_database_settings_are_reported(monkeypatch):
    monkeypatch.setattr("alumni_connect.config.load_dotenv", lambda *args, **kwargs: None)
    for name in ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD", "SECRET_KEY"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ConfigurationError, match="DB_HOST"):
        load_config()


def test_database_url_built_from_settings(monkeypatch):
    monkeypatch.setattr("alumni_connect.config.load_dotenv", lambda *args, **kwargs: None)
    for name, value in {"DB_HOST": "127.0.0.1", "DB_PORT": "3306", "DB_NAME": "alumni",
                        "DB_USER": "app", "DB_PASSWORD": "p@ss:word", "SECRET_KEY": "key"}.items():
        monkeypatch.setenv(name, value)
    url = load_config()["SQLALCHEMY_DATABASE_URI"]
    assert url.drivername == "mysql+pymysql" and url.password == "p@ss:word" and url.database == "alumni"


def test_secure_session_cookie_setting(monkeypatch):
    monkeypatch.setattr("alumni_connect.config.load_dotenv", lambda *args, **kwargs: None)
    for name, value in {"DB_HOST": "127.0.0.1", "DB_PORT": "3306", "DB_NAME": "alumni",
                        "DB_USER": "app", "DB_PASSWORD": "password", "SECRET_KEY": "key",
                        "SESSION_COOKIE_SECURE": "1"}.items():
        monkeypatch.setenv(name, value)
    assert load_config()["SESSION_COOKIE_SECURE"] is True


def test_times_shown_in_india_time(app):
    from datetime import datetime
    shown = app.jinja_env.filters["local"](datetime(2026, 10, 20, 13, 5), "%d %b %Y, %H:%M")
    assert shown == "20 Oct 2026, 18:35"


def test_forms_require_csrf_token_outside_tests():
    app = create_app({"TESTING": True, "SECRET_KEY": "test-only", "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    response = app.test_client().post("/student/login", data={"email": "a@example.com", "password": "x"})
    assert response.status_code == 400


def test_forwarded_public_host_can_post_but_other_sites_cannot():
    from alumni_connect import create_app
    from alumni_connect.extensions import db
    proxied = create_app({"TESTING": True, "SECRET_KEY": "test-only", "SQLALCHEMY_DATABASE_URI": "sqlite://",
                          "WTF_CSRF_ENABLED": False, "PUBLIC_HOSTS": ["nhce-alumni-connect.netlify.app"]})
    with proxied.app_context():
        db.create_all()
        web = proxied.test_client()
        form = {"email": "s@example.com", "password": "password123"}
        https = {"base_url": "https://tunnel.trycloudflare.com"}
        ok = web.post("/student/login", data=form, **https,
                      headers={"Referer": "https://nhce-alumni-connect.netlify.app/student/login"})
        bad = web.post("/student/login", data=form, headers={"Referer": "https://evil.example.com/"}, **https)
        assert ok.status_code == 200 and bad.status_code == 400


def test_pages_are_never_shared_from_a_cache(client):
    assert client.get("/").headers["Cache-Control"] == "private, no-store"
