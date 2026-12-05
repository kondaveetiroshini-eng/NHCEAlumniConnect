from alumni_connect.extensions import db
from alumni_connect.models import User


def register(client, role, number):
    return client.post(f"/{role}/register", data={
        "full_name": f"Demo {role} {number}", "email": f"demo.{role}{number}@example.com",
        "password": "password123", "confirm_password": "password123"})


def test_default_still_requires_email_and_approval(client):
    register(client, "student", 1)
    user = db.session.scalar(db.select(User))
    assert user.email_verified is False and user.is_approved is False


def test_demo_mode_creates_many_ready_accounts_of_both_roles(client, app):
    app.config.update(REQUIRE_EMAIL_VERIFICATION=False, AUTO_APPROVE_SIGNUPS=True)
    for number in range(1, 26):
        for role in ("student", "alumni"):
            response = register(client, role, number)
            assert response.location.endswith("/profile")
            assert client.get("/forum/").status_code == 200
            client.post("/logout")
            signed_in = client.post(f"/{role}/login", data={"email": f"demo.{role}{number}@example.com",
                                                            "password": "password123"})
            assert signed_in.location.endswith("/feed/")
            client.post("/logout")
    users = db.session.scalars(db.select(User)).all()
    assert len(users) == 50 and all(user.is_approved and user.email_verified for user in users)


def test_skip_verification_but_keep_approval(client, app):
    app.config.update(REQUIRE_EMAIL_VERIFICATION=False, AUTO_APPROVE_SIGNUPS=False)
    register(client, "alumni", 1)
    user = db.session.scalar(db.select(User))
    assert user.email_verified and not user.is_approved
    assert client.get("/forum/").location.endswith("/profile")


def test_duplicate_email_is_still_rejected(client, app):
    app.config.update(REQUIRE_EMAIL_VERIFICATION=False, AUTO_APPROVE_SIGNUPS=True)
    register(client, "student", 1)
    client.post("/logout")
    response = client.post("/alumni/register", data={"full_name": "Copy", "email": "demo.student1@example.com",
                                                      "password": "password123", "confirm_password": "password123"})
    assert b"already exists" in response.data
