import re

from alumni_connect.extensions import db
from alumni_connect.models import Connection, Notification, Question, User
from alumni_connect.notifications import hub, same_origin


def sent(app):
    return app.extensions.get("sent_mail", [])


def link_in(message, path):
    return re.search(rf"{path}/(\S+)", plain_text(message)).group(1)


def plain_text(message):
    part = message.get_body(preferencelist=("plain",)) if message.is_multipart() else message
    return part.get_content()


def reset_code_in(message):
    return re.search(r"(?m)^.*?: (\d{6})$", plain_text(message), re.MULTILINE).group(1)


def register(client, email="new@example.com"):
    return client.post("/student/register", data={"full_name": "New Student", "email": email,
                                                  "password": "password123", "confirm_password": "password123"})


def test_new_signup_must_verify_email(client, app):
    register(client)
    user = db.session.scalar(db.select(User).filter_by(email="new@example.com"))
    assert user.email_verified is False
    assert sent(app)[-1]["To"] == "new@example.com"
    blocked = client.post("/student/login", data={"email": "new@example.com", "password": "password123"})
    assert "confirm your email" in blocked.get_data(as_text=True)
    token = link_in(sent(app)[-1], "/verify-email")
    client.get(f"/verify-email/{token}")
    assert db.session.get(User, user.id).email_verified is True
    signed_in = client.post("/student/login", data={"email": "new@example.com", "password": "password123"})
    assert signed_in.status_code == 302


def test_bad_verification_link(client):
    response = client.get("/verify-email/not-a-real-token", follow_redirects=True)
    assert "invalid or has expired" in response.get_data(as_text=True)


def test_resend_verification_does_not_reveal_accounts(client, app):
    register(client)
    before = len(sent(app))
    first = client.post("/resend-verification", data={"email": "new@example.com"}, follow_redirects=True)
    second = client.post("/resend-verification", data={"email": "nobody@example.com"}, follow_redirects=True)
    assert len(sent(app)) == before + 1
    assert "If an account exists" in first.get_data(as_text=True)
    assert "If an account exists" in second.get_data(as_text=True)


def test_forgot_password_emails_code_and_resets_password(client, app, make_user, login):
    user = make_user("student")
    response = client.post("/forgot-password", data={"email": user.email})
    assert response.status_code == 302 and response.location.endswith("/reset-password")
    assert len(sent(app)) == 1
    message = sent(app)[0]
    assert message["To"] == user.email
    assert message["From"] == "NHCE Alumni Connect <nhcealumniconnect@gmail.com>"
    assert message["Subject"] == "Verify your identity"
    text = plain_text(message)
    assert "Your NHCE Alumni Connect password reset code is:" in text
    assert "This code expires in 10 minutes." in text
    assert "/reset-password/" not in text
    html = message.get_body(preferencelist=("html",)).get_content()
    assert "Verify your identity" in html
    assert "Code requested" in html
    assert "background:#fff" in html
    code = reset_code_in(message)
    client.post("/reset-password", data={
        "email": user.email, "code": code, "password": "brand-new-pass",
        "confirm_password": "brand-new-pass"})
    assert login(user, "brand-new-pass").status_code == 302
    assert db.session.scalar(db.select(User).filter_by(id=user.id)).check_password("brand-new-pass")


def test_reset_code_requests_are_generic_and_throttled(client, app, make_user):
    user = make_user("alumni")
    first = client.post("/forgot-password", data={"email": user.email}, follow_redirects=True)
    second = client.post("/forgot-password", data={"email": user.email}, follow_redirects=True)
    unknown = client.post("/forgot-password", data={"email": "nobody@example.com"}, follow_redirects=True)
    assert len(sent(app)) == 1
    assert sent(app)[0]["To"] == user.email
    assert sent(app)[0]["From"] == "NHCE Alumni Connect <nhcealumniconnect@gmail.com>"
    assert "If an account exists" in first.get_data(as_text=True)
    assert "If an account exists" in second.get_data(as_text=True)
    assert "If an account exists" in unknown.get_data(as_text=True)


def test_reset_email_waits_for_smtp_delivery(client, app, make_user, monkeypatch):
    from alumni_connect import mail

    user = make_user("alumni")
    delivered = []
    app.config["MAIL_SERVER"] = "smtp.example.test"
    monkeypatch.setattr(mail, "deliver", lambda settings, message: delivered.append((settings, message)))

    response = client.post("/forgot-password", data={"email": user.email})

    assert response.status_code == 302
    assert len(delivered) == 1
    assert delivered[0][1]["To"] == user.email


def test_reset_smtp_failure_removes_undelivered_code(client, app, make_user, monkeypatch):
    import smtplib

    from alumni_connect import mail
    from alumni_connect.models import PasswordResetCode

    user = make_user("student")
    app.config["MAIL_SERVER"] = "smtp.example.test"

    def fail_delivery(settings, message):
        raise smtplib.SMTPException("SMTP unavailable")

    monkeypatch.setattr(mail, "deliver", fail_delivery)

    response = client.post("/forgot-password", data={"email": user.email})

    assert response.status_code == 302
    assert db.session.scalar(db.select(PasswordResetCode).filter_by(user_id=user.id)) is None


def test_reset_code_expires_and_is_limited_to_five_attempts(client, app, make_user):
    from datetime import timedelta

    from alumni_connect.models import PasswordResetCode, utcnow

    user = make_user("student")
    client.post("/forgot-password", data={"email": user.email})
    code = reset_code_in(sent(app)[-1])
    wrong_code = f"{(int(code) + 1) % 1_000_000:06d}"
    for _ in range(5):
        response = client.post("/reset-password", data={
            "email": user.email, "code": wrong_code, "password": "brand-new-pass",
            "confirm_password": "brand-new-pass"})
        assert response.status_code == 200 and b"invalid or expired" in response.data
    reset = db.session.scalar(db.select(PasswordResetCode).filter_by(user_id=user.id))
    assert reset is not None and reset.attempts == 5
    assert user.check_password("password123")

    reset.created_at = utcnow() - timedelta(seconds=61)
    db.session.commit()
    client.post("/forgot-password", data={"email": user.email})
    reset = db.session.scalar(db.select(PasswordResetCode).filter_by(user_id=user.id))
    reset.expires_at = utcnow() - timedelta(seconds=1)
    db.session.commit()
    expired = reset_code_in(sent(app)[-1])
    response = client.post("/reset-password", data={
        "email": user.email, "code": expired, "password": "brand-new-pass",
        "confirm_password": "brand-new-pass"})
    assert response.status_code == 200 and b"invalid or expired" in response.data
    assert user.check_password("password123")


def test_legacy_reset_link_still_works(client, make_user, login):
    from alumni_connect.auth import make_token

    user = make_user("student")
    token = make_token(user, "reset-password")
    client.post(f"/reset-password/{token}", data={
        "password": "brand-new-pass", "confirm_password": "brand-new-pass"})
    assert login(user, "brand-new-pass").status_code == 302


def test_reply_notifies_question_author_with_email(client, app, make_user, login):
    student = make_user("student")
    alumnus = make_user("alumni")
    question = Question(author_id=student.id, title="Internships?", body="How?", topic="Internships")
    db.session.add(question)
    db.session.commit()
    login(alumnus)
    client.post(f"/forum/{question.id}/answer", data={"body": "Apply early."})
    item = db.session.scalar(db.select(Notification).filter_by(user_id=student.id))
    assert item.kind == "answer" and "Internships?" in item.text
    assert sent(app)[-1]["To"] == student.email


def test_bell_count_and_opening_marks_read(client, make_user, login):
    student = make_user("student")
    db.session.add(Notification(user_id=student.id, kind="test", text="Hello", link="/forum/"))
    db.session.commit()
    login(student)
    page = client.get("/forum/").get_data(as_text=True)
    assert 'class="bell-count">1<' in page
    item = db.session.scalar(db.select(Notification))
    response = client.get(f"/notifications/{item.id}")
    assert response.headers["Location"].endswith("/forum/")
    assert db.session.get(Notification, item.id).is_read is True


def test_live_updates_can_be_disabled_for_production_http_server(client, app, make_user, login):
    login(make_user("student"))
    assert 'data-live="1"' in client.get("/forum/").get_data(as_text=True)

    app.config["LIVE_UPDATES_ENABLED"] = False
    page = client.get("/forum/").get_data(as_text=True)
    assert 'data-live="1"' not in page


def test_cannot_open_someone_elses_notification(client, make_user, login):
    other = make_user("student")
    db.session.add(Notification(user_id=other.id, kind="test", text="Private", link="/forum/"))
    db.session.commit()
    login(make_user("student"))
    assert client.get("/notifications/1").status_code == 404
    assert "Private" not in client.get("/notifications/").get_data(as_text=True)


def test_connection_flow_notifies_both_sides(client, app, make_user, login):
    student = make_user("student")
    alumnus = make_user("alumni")
    login(student)
    client.post(f"/connections/request/{alumnus.id}", data={"note": "Hi, can you help?"})
    assert db.session.scalar(db.select(Notification).filter_by(user_id=alumnus.id)).kind == "request"
    client.post("/logout")
    login(alumnus)
    connection = db.session.scalar(db.select(Connection))
    client.post(f"/connections/{connection.id}/accept")
    assert db.session.scalar(db.select(Notification).filter_by(user_id=student.id)).kind == "accepted"


def test_live_message_is_pushed_to_both_people(client, make_user, login):
    student = make_user("student")
    alumnus = make_user("alumni")
    connection = Connection(student_id=student.id, alumni_id=alumnus.id, note="Hi", status="accepted")
    db.session.add(connection)
    db.session.commit()
    student_inbox = hub.subscribe(student.id)
    alumni_inbox = hub.subscribe(alumnus.id)
    try:
        login(student)
        response = client.post(f"/connections/{connection.id}/messages", data={"body": "Hello!"},
                               headers={"X-Requested-With": "fetch"})
        assert response.status_code == 201
        assert student_inbox.get_nowait()["body"] == "Hello!"
        events = [alumni_inbox.get_nowait(), alumni_inbox.get_nowait()]
        assert {event["type"] for event in events} == {"notification", "message"}
    finally:
        hub.unsubscribe(student.id, student_inbox)
        hub.unsubscribe(alumnus.id, alumni_inbox)


def test_approval_notifies_member(client, app, make_user, login):
    pending = make_user("student", approved=False)
    login(make_user("admin"))
    client.post(f"/admin/members/{pending.id}/approve")
    assert db.session.scalar(db.select(Notification).filter_by(user_id=pending.id)).kind == "approved"
    assert "approved" in sent(app)[-1]["Subject"]


def test_websocket_origin_check(app):
    with app.test_request_context("/ws", headers={"Origin": "http://localhost", "Host": "localhost"}):
        assert same_origin()
    with app.test_request_context("/ws", headers={"Origin": "http://evil.example", "Host": "localhost"}):
        assert not same_origin()
    with app.test_request_context("/ws", headers={"Host": "localhost"}):
        assert not same_origin()


def test_csp_allows_same_host_websocket(client):
    policy = client.get("/").headers["Content-Security-Policy"]
    assert "connect-src 'self' ws://localhost wss://localhost" in policy


def test_email_links_use_saved_public_link_but_never_a_bad_one(app, tmp_path):
    from alumni_connect.mail import site_url
    link_file = tmp_path / "public_link.txt"
    app.config["PUBLIC_LINK_FILE"] = str(link_file)
    with app.app_context():
        assert site_url("/x") == "http://127.0.0.1:5000/x"
        link_file.write_text("https://jake-oaks-1.trycloudflare.com\n", encoding="utf-8")
        assert site_url("/x") == "https://jake-oaks-1.trycloudflare.com/x"
        link_file.write_text("https://evil.example.com", encoding="utf-8")
        assert site_url("/x") == "http://127.0.0.1:5000/x"
        app.config["SITE_URL"] = "https://alumni.example.edu"
        assert site_url("/x") == "https://alumni.example.edu/x"


def test_send_test_email_explains_missing_settings(app):
    result = app.test_cli_runner().invoke(args=["send-test-email", "me@example.com"])
    assert result.exit_code != 0 and "MAIL_SERVER" in result.output
