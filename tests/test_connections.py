from alumni_connect.extensions import db
from alumni_connect.models import Connection, Message


def request_connection(client, alumni, note="Hello, could you guide me?"):
    return client.post(f"/connections/request/{alumni.id}", data={"note": note})


def test_student_sends_request_once(client, make_user, login):
    student, alumni = make_user("student"), make_user("alumni", full_name="Kind Alumni")
    login(student)
    request_connection(client, alumni)
    request_connection(client, alumni)
    assert db.session.scalar(db.select(db.func.count(Connection.id))) == 1
    assert b"Waiting for Kind Alumni to accept" in client.get(f"/alumni-directory/{alumni.id}").data


def test_request_needs_listed_alumni_and_a_note(client, make_user, login):
    other_student, pending_alumni, alumni = make_user("student"), make_user("alumni", approved=False), make_user("alumni")
    login(make_user("student"))
    assert request_connection(client, other_student).status_code == 404
    assert request_connection(client, pending_alumni).status_code == 404
    request_connection(client, alumni, note="")
    assert db.session.scalar(db.select(db.func.count(Connection.id))) == 0


def test_only_students_request_and_only_alumni_respond(client, make_user, login):
    student, alumni = make_user("student"), make_user("alumni")
    login(alumni)
    assert request_connection(client, make_user("alumni")).status_code == 403
    connection = Connection(student_id=student.id, alumni_id=alumni.id, note="Hi")
    db.session.add(connection)
    db.session.commit()
    client.post("/logout")
    login(student)
    assert client.post(f"/connections/{connection.id}/accept").status_code == 403


def test_alumni_accepts_and_both_message_privately(client, make_user, login):
    student, alumni = make_user("student", full_name="Asking Student"), make_user("alumni")
    login(student)
    request_connection(client, alumni, note="Please guide me on resumes.")
    connection = db.session.scalar(db.select(Connection))
    assert client.get(f"/connections/{connection.id}").status_code == 302
    assert client.post(f"/connections/{connection.id}/messages", data={"body": "Too early"}).status_code == 400
    client.post("/logout")

    login(alumni)
    assert b"1 new" in client.get("/forum/").data
    page = client.get("/connections/").data
    assert b"Asking Student" in page and b"Please guide me on resumes." in page
    client.post(f"/connections/{connection.id}/accept")
    client.post(f"/connections/{connection.id}/messages", data={"body": "Happy to help."})
    client.post("/logout")

    login(student)
    client.post(f"/connections/{connection.id}/messages", data={"body": "Thank you!"})
    page = client.get(f"/connections/{connection.id}").data
    assert b"Happy to help." in page and b"Thank you!" in page
    assert db.session.scalar(db.select(db.func.count(Message.id))) == 2


def test_messages_are_private_even_from_admin(client, make_user, login):
    student, alumni = make_user("student"), make_user("alumni")
    connection = Connection(student_id=student.id, alumni_id=alumni.id, note="Hi", status="accepted")
    db.session.add(connection)
    db.session.commit()
    for outsider in (make_user("student"), make_user("alumni"), make_user("admin")):
        login(outsider)
        assert client.get(f"/connections/{connection.id}").status_code == 404
        assert client.post(f"/connections/{connection.id}/messages", data={"body": "x"}).status_code == 404
        client.post("/logout")


def test_declined_request_is_shown_and_cannot_be_resent(client, make_user, login):
    student, alumni = make_user("student"), make_user("alumni", full_name="Busy Alumni")
    connection = Connection(student_id=student.id, alumni_id=alumni.id, note="Hi")
    db.session.add(connection)
    db.session.commit()
    login(alumni)
    client.post(f"/connections/{connection.id}/decline")
    assert client.post(f"/connections/{connection.id}/accept").status_code == 400
    client.post("/logout")
    login(student)
    assert b"not available for private messages" in client.get(f"/alumni-directory/{alumni.id}").data
    request_connection(client, alumni)
    assert db.session.scalar(db.select(db.func.count(Connection.id))) == 1


def test_message_text_is_escaped(client, make_user, login):
    student, alumni = make_user("student"), make_user("alumni")
    connection = Connection(student_id=student.id, alumni_id=alumni.id, note="Hi", status="accepted")
    db.session.add(connection)
    db.session.commit()
    login(student)
    client.post(f"/connections/{connection.id}/messages", data={"body": "<script>alert(1)</script>"})
    page = client.get(f"/connections/{connection.id}").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page
