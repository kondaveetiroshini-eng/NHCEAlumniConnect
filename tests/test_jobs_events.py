from datetime import date, timedelta

from alumni_connect import assistant
from alumni_connect.extensions import db
from alumni_connect.models import Answer, AnswerVote, Event, EventRSVP, Job, Notification, Question, utcnow

JOB = {"title": "Data Intern", "company": "Sample Co", "kind": "Internship", "location": "Bengaluru",
       "skills": "Python, SQL", "description": "Help the data team.", "apply_url": "", "is_open": "y"}


def event_form(**changes):
    starts = (utcnow() + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")
    return {"title": "Career talk", "starts_at": starts, "location": "Seminar hall", "join_url": "",
            "capacity": "", "description": "Q&A with alumni."} | changes


# Jobs

def test_alumni_post_job_and_matching_students_are_notified(client, make_user, login):
    fit = make_user("student", skills="Python, SQL, Excel")
    make_user("student", skills="AutoCAD")
    login(make_user("alumni"))
    response = client.post("/jobs/new", data=JOB)
    job = db.session.scalar(db.select(Job))
    assert response.headers["Location"].endswith(f"/jobs/{job.id}")
    notes = db.session.scalars(db.select(Notification).filter_by(kind="job")).all()
    assert [note.user_id for note in notes] == [fit.id]


def test_students_cannot_post_jobs(client, make_user, login):
    login(make_user("student"))
    assert client.get("/jobs/new").status_code == 403


def test_job_list_shows_fit_and_hides_closed_and_expired(client, make_user, login):
    alumnus = make_user("alumni")
    db.session.add_all([
        Job(poster_id=alumnus.id, title="Open role", company="A", skills="Python", description="x"),
        Job(poster_id=alumnus.id, title="Closed role", company="B", description="x", is_open=False),
        Job(poster_id=alumnus.id, title="Expired role", company="C", description="x",
            deadline=date.today() - timedelta(days=1)),
        Job(poster_id=alumnus.id, title="Hidden role", company="D", description="x", is_hidden=True)])
    db.session.commit()
    login(make_user("student", skills="Python"))
    page = client.get("/jobs/").get_data(as_text=True)
    assert "Open role" in page and "Your fit: 100%" in page
    assert "Closed role" not in page and "Expired role" not in page and "Hidden role" not in page
    assert "Closed role" in client.get("/jobs/?closed=1").get_data(as_text=True)


def test_job_apply_link_must_be_https(client, make_user, login):
    login(make_user("alumni"))
    response = client.post("/jobs/new", data=JOB | {"apply_url": "javascript:alert(1)"})
    assert response.status_code == 200 and db.session.scalar(db.select(Job)) is None


def test_only_poster_or_admin_can_edit(client, make_user, login):
    owner = make_user("alumni")
    job = Job(poster_id=owner.id, title="Role", company="A", description="x")
    db.session.add(job)
    db.session.commit()
    login(make_user("alumni"))
    assert client.get(f"/jobs/{job.id}/edit").status_code == 403
    assert client.post(f"/jobs/{job.id}/toggle-open").status_code == 403


# Events

def test_host_event_rsvp_and_capacity(client, make_user, login):
    host = make_user("alumni")
    login(host)
    client.post("/events/new", data=event_form(capacity="1", join_url="https://meet.example.com/x"))
    event = db.session.scalar(db.select(Event))
    assert event.capacity == 1 and event.starts_at > utcnow()
    client.post("/logout")
    first, second = make_user("student"), make_user("student")
    login(first)
    assert "https://meet.example.com/x" not in client.get(f"/events/{event.id}").get_data(as_text=True)
    client.post(f"/events/{event.id}/rsvp")
    assert "https://meet.example.com/x" in client.get(f"/events/{event.id}").get_data(as_text=True)
    assert db.session.scalar(db.select(Notification).filter_by(user_id=host.id, kind="rsvp"))
    client.post("/logout")
    login(second)
    client.post(f"/events/{event.id}/rsvp")
    assert db.session.scalar(db.select(db.func.count(EventRSVP.id))) == 1


def test_past_time_is_rejected(client, make_user, login):
    login(make_user("alumni"))
    past = (utcnow() - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    client.post("/events/new", data=event_form(starts_at=past))
    assert db.session.scalar(db.select(Event)) is None


def test_cancel_notifies_attendees(client, app, make_user, login):
    host = make_user("alumni")
    student = make_user("student")
    event = Event(host_id=host.id, title="Talk", description="x", starts_at=utcnow() + timedelta(days=1))
    db.session.add(event)
    db.session.flush()
    db.session.add(EventRSVP(event_id=event.id, user_id=student.id))
    db.session.commit()
    login(host)
    client.post(f"/events/{event.id}/cancel")
    assert db.session.get(Event, event.id).is_cancelled
    assert db.session.scalar(db.select(Notification).filter_by(user_id=student.id, kind="event"))
    assert "Cancelled" in app.extensions["sent_mail"][-1]["Subject"]


def test_students_cannot_host(client, make_user, login):
    login(make_user("student"))
    assert client.get("/events/new").status_code == 403


# Forum votes and accepted answers

def make_thread(make_user):
    student = make_user("student")
    alumnus = make_user("alumni")
    question = Question(author_id=student.id, title="Help?", body="x", topic="Careers")
    db.session.add(question)
    db.session.flush()
    answer = Answer(question_id=question.id, author_id=alumnus.id, body="Do this.")
    db.session.add(answer)
    db.session.commit()
    return student, alumnus, question, answer


def test_vote_toggles_and_no_self_votes(client, make_user, login):
    student, alumnus, question, answer = make_thread(make_user)
    login(student)
    client.post(f"/forum/answers/{answer.id}/vote")
    assert db.session.scalar(db.select(db.func.count(AnswerVote.id))) == 1
    assert "Helpful &middot; 1" in client.get(f"/forum/{question.id}").get_data(as_text=True)
    client.post(f"/forum/answers/{answer.id}/vote")
    assert db.session.scalar(db.select(db.func.count(AnswerVote.id))) == 0
    client.post("/logout")
    login(alumnus)
    assert client.post(f"/forum/answers/{answer.id}/vote").status_code == 403


def test_asker_accepts_answer_and_alumnus_is_notified(client, make_user, login):
    student, alumnus, question, answer = make_thread(make_user)
    login(student)
    client.post(f"/forum/answers/{answer.id}/accept")
    assert db.session.get(Answer, answer.id).is_accepted
    assert db.session.scalar(db.select(Notification).filter_by(user_id=alumnus.id, kind="accepted-answer"))
    assert "Answered" in client.get("/forum/").get_data(as_text=True)


def test_only_asker_can_accept(client, make_user, login):
    _, _, _, answer = make_thread(make_user)
    login(make_user("student"))
    assert client.post(f"/forum/answers/{answer.id}/accept").status_code == 403


# Buddy

def test_buddy_lists_jobs_by_fit_and_events(client, make_user, login):
    alumnus = make_user("alumni")
    db.session.add_all([Job(poster_id=alumnus.id, title="Welding job", company="M", skills="Welding", description="x"),
                        Job(poster_id=alumnus.id, title="Python intern", company="D", kind="Internship",
                            skills="Python", description="x"),
                        Event(host_id=alumnus.id, title="Resume clinic", description="x",
                              starts_at=utcnow() + timedelta(days=2))])
    db.session.commit()
    login(make_user("student", skills="Python"))
    assistant._hits.clear()
    jobs = client.post("/assistant/chat", json={"messages": [{"role": "user", "content": "show me jobs"}]})
    reply = jobs.get_json()["reply"]
    assert reply.index("Python intern") < reply.index("Welding job") and "100% fit" in reply
    events = client.post("/assistant/chat", json={"messages": [{"role": "user", "content": "any upcoming events?"}]})
    assert "Resume clinic" in events.get_json()["reply"]
