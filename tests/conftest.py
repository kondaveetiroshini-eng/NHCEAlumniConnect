import pytest

from alumni_connect import create_app
from alumni_connect.extensions import db
from alumni_connect.models import Profile, User

PASSWORD = "password123"


@pytest.fixture
def app():
    # A throwaway in-memory database, so tests never touch the real MySQL data.
    application = create_app({"TESTING": True, "SECRET_KEY": "test-only",
                              "SQLALCHEMY_DATABASE_URI": "sqlite://", "WTF_CSRF_ENABLED": False})
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def make_user(app):
    counter = {"next": 0}

    def factory(role="student", approved=True, active=True, **profile_fields):
        counter["next"] += 1
        user = User(email=f"{role}{counter['next']}@example.com", role=role,
                    is_approved=approved, is_active=active)
        user.set_password(PASSWORD)
        if role != "admin":
            profile_fields.setdefault("full_name", f"{role.title()} {counter['next']}")
            user.profile = Profile(**profile_fields)
        db.session.add(user)
        db.session.commit()
        return user
    return factory


@pytest.fixture
def login(client):
    def sign_in(user, password=PASSWORD):
        return client.post(f"/{user.role}/login", data={"email": user.email, "password": password})
    return sign_in
