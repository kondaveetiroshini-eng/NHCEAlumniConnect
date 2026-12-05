from alumni_connect.extensions import db
from alumni_connect.models import User


def test_register_creates_unapproved_member_with_profile(client):
    response = client.post("/student/register", data={
        "full_name": "New Student", "email": "New@Example.com",
        "password": "password123", "confirm_password": "password123"})
    assert response.status_code == 302
    user = db.session.scalar(db.select(User).filter_by(email="new@example.com"))
    assert user.role == "student" and not user.is_approved
    assert user.profile.full_name == "New Student"
    assert user.password_hash != "password123"


def test_duplicate_email_rejected(client, make_user):
    existing = make_user("alumni")
    response = client.post("/alumni/register", data={
        "full_name": "Copy", "email": existing.email, "password": "password123", "confirm_password": "password123"})
    assert b"already exists" in response.data


def test_admin_cannot_self_register(client):
    assert client.get("/admin/register").status_code == 404


def test_login_and_landing_by_role(client, make_user, login):
    assert login(make_user("student")).location.endswith("/feed/")
    client.post("/logout")
    assert login(make_user("admin")).location.endswith("/admin/")


def test_wrong_role_page_rejects_login(client, make_user):
    student = make_user("student")
    response = client.post("/alumni/login", data={"email": student.email, "password": "password123"})
    assert b"Email or password is incorrect" in response.data


def test_wrong_password_and_deactivated_rejected(client, make_user, login):
    assert b"incorrect" in login(make_user("student"), password="wrong-password").data
    assert b"incorrect" in login(make_user("student", active=False)).data


def test_unapproved_member_sent_to_profile(client, make_user, login):
    login(make_user("student", approved=False))
    response = client.get("/forum/")
    assert response.status_code == 302 and response.location.endswith("/profile")
    assert client.get("/profile").status_code == 200


def test_signed_out_visitor_redirected_to_login(client):
    response = client.get("/forum/")
    assert response.status_code == 302 and "/student/login" in response.location


def test_next_only_follows_local_paths(client, make_user):
    user = make_user("student")
    response = client.post("/student/login?next=//evil.example", data={"email": user.email, "password": "password123"})
    assert response.location.endswith("/feed/")


def test_logout(client, make_user, login):
    login(make_user("student"))
    assert client.get("/logout").status_code == 405
    client.post("/logout")
    assert client.get("/forum/").status_code == 302
