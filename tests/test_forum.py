from alumni_connect.extensions import db
from alumni_connect.models import Answer, Question


def ask(student, title="How do I prepare for interviews?", hidden=False):
    question = Question(author_id=student.id, title=title, body="Details", topic="Careers", is_hidden=hidden)
    db.session.add(question)
    db.session.commit()
    return question


def test_student_asks_question(client, make_user, login):
    login(make_user("student"))
    response = client.post("/forum/ask", data={"title": "Which skills matter?", "topic": "Careers", "body": "Details"})
    assert response.status_code == 302
    assert b"Which skills matter?" in client.get("/forum/").data


def test_alumni_cannot_ask_and_other_students_cannot_reply(client, make_user, login):
    question = ask(make_user("student"))
    login(make_user("alumni"))
    assert client.get("/forum/ask").status_code == 403
    client.post("/logout")
    login(make_user("student"))
    assert client.post(f"/forum/{question.id}/answer", data={"body": "Hi"}).status_code == 403


def test_asker_can_follow_up_but_question_stays_unanswered(client, make_user, login):
    student, alumni = make_user("student", full_name="Curious Student"), make_user("alumni")
    question = ask(student, "Follow-up question")
    login(student)
    client.post(f"/forum/{question.id}/answer", data={"body": "Adding more detail."})
    page = client.get(f"/forum/{question.id}").data
    assert b"Adding more detail." in page and b"Student who asked" in page
    client.post("/logout")
    login(alumni)
    assert b"Follow-up question" in client.get("/forum/?show=unanswered").data


def test_alumni_answers_question(client, make_user, login):
    question = ask(make_user("student"))
    alumni = make_user("alumni", full_name="Helpful Alumni")
    login(alumni)
    client.post(f"/forum/{question.id}/answer", data={"body": "Practise data structures."})
    page = client.get(f"/forum/{question.id}").data
    assert b"Practise data structures." in page and b"Helpful Alumni" in page


def test_alumni_see_unanswered_first(client, make_user, login):
    student, alumni = make_user("student"), make_user("alumni")
    answered = ask(student, "Answered question")
    ask(student, "Open question")
    db.session.add(Answer(question_id=answered.id, author_id=alumni.id, body="Done"))
    db.session.commit()
    login(alumni)
    page = client.get("/forum/").data
    assert b"Open question" in page and b"Answered question" not in page
    assert b"Answered question" in client.get("/forum/?show=all").data


def test_topic_filter(client, make_user, login):
    student = make_user("student")
    ask(student, "Careers question")
    db.session.add(Question(author_id=student.id, title="Projects question", body="x", topic="Projects"))
    db.session.commit()
    login(student)
    page = client.get("/forum/?topic=Projects").data
    assert b"Projects question" in page and b"Careers question" not in page


def test_admin_hides_question_from_members(client, make_user, login):
    student = make_user("student")
    question = ask(student)
    login(make_user("admin"))
    client.post(f"/forum/{question.id}/toggle-hidden")
    assert db.session.get(Question, question.id).is_hidden
    assert client.get(f"/forum/{question.id}").status_code == 200
    client.post("/logout")
    login(student)
    assert client.get(f"/forum/{question.id}").status_code == 404


def test_hidden_answer_not_shown_to_members(client, make_user, login):
    student, alumni = make_user("student"), make_user("alumni")
    question = ask(student)
    db.session.add(Answer(question_id=question.id, author_id=alumni.id, body="Removed text", is_hidden=True))
    db.session.commit()
    login(student)
    assert b"Removed text" not in client.get(f"/forum/{question.id}").data


def test_members_cannot_hide_posts(client, make_user, login):
    question = ask(make_user("student"))
    login(make_user("alumni"))
    assert client.post(f"/forum/{question.id}/toggle-hidden").status_code == 403


def test_question_text_is_escaped(client, make_user, login):
    student = make_user("student")
    question = ask(student, title="<script>alert(1)</script>")
    login(student)
    page = client.get(f"/forum/{question.id}").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page
