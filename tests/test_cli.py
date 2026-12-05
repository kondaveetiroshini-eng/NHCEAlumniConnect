from alumni_connect.extensions import db
from alumni_connect.models import Question, User

PASSWORDS = "sample-pass1\nsample-pass1\n"


def test_seed_sample_adds_labelled_fictional_data(app):
    result = app.test_cli_runner().invoke(args=["seed-sample"], input=PASSWORDS)
    assert result.exit_code == 0, result.output
    users = db.session.scalars(db.select(User)).all()
    assert users and all(user.is_sample and user.email.endswith("@example.com") for user in users)
    assert all("(Sample)" in user.profile.full_name and user.profile.linkedin_url == "" for user in users)
    assert db.session.scalar(db.select(db.func.count(Question.id))) == 5
    replies = db.session.get(Question, 1).answers
    assert [reply.author.role for reply in replies[:3]] == ["alumni", "student", "alumni"]
    assert "sample-pass1" not in result.output


def test_seed_sample_runs_only_once(app):
    runner = app.test_cli_runner()
    runner.invoke(args=["seed-sample"], input=PASSWORDS)
    count = db.session.scalar(db.select(db.func.count(User.id)))
    result = runner.invoke(args=["seed-sample"], input=PASSWORDS)
    assert result.exit_code != 0 and "already loaded" in result.output
    assert db.session.scalar(db.select(db.func.count(User.id))) == count


def test_seed_sample_skips_emails_already_in_use(app, make_user):
    existing = User(email="sample.student1@example.com", role="student")
    existing.set_password("existing-pass")
    db.session.add(existing)
    db.session.commit()
    result = app.test_cli_runner().invoke(args=["seed-sample"], input=PASSWORDS)
    assert result.exit_code == 0, result.output
    assert not existing.is_sample and existing.check_password("existing-pass")
    assert "sample.student4@example.com" in result.output


def test_create_admin(app):
    result = app.test_cli_runner().invoke(args=["create-admin"], input="Admin@Example.com\nadmin-pass1\nadmin-pass1\n")
    assert result.exit_code == 0, result.output
    admin = db.session.scalar(db.select(User).filter_by(email="admin@example.com"))
    assert admin.role == "admin" and admin.is_approved and admin.check_password("admin-pass1")


def test_remove_sample_keeps_real_people_and_their_data(app, make_user):
    from datetime import timedelta
    from alumni_connect.models import Job, MentorSlot, utcnow
    runner = app.test_cli_runner()
    runner.invoke(args=["seed-sample"], input=PASSWORDS)
    runner.invoke(args=["seed-sample-extras"])
    real_alumnus = make_user("alumni", full_name="Real Alumnus")
    real_student = make_user("student", full_name="Real Student")
    sample_student = db.session.scalar(db.select(User).filter_by(is_sample=True, role="student"))
    real_question = Question(author_id=real_student.id, title="Real question", body="x", topic="Careers")
    slot = MentorSlot(alumni_id=real_alumnus.id, starts_at=utcnow() + timedelta(days=1), status="booked",
                      student_id=sample_student.id, topic="t")
    db.session.add_all([real_question, slot, Job(poster_id=real_alumnus.id, title="Real job", company="A", description="x")])
    db.session.commit()

    result = runner.invoke(args=["remove-sample", "--yes"])
    assert result.exit_code == 0, result.output
    assert db.session.scalar(db.select(db.func.count(User.id)).filter_by(is_sample=True)) == 0
    assert {user.id for user in db.session.scalars(db.select(User))} == {real_alumnus.id, real_student.id}
    assert [q.title for q in db.session.scalars(db.select(Question))] == ["Real question"]
    assert [job.title for job in db.session.scalars(db.select(Job))] == ["Real job"]
    db.session.refresh(slot)
    assert slot.status == "open" and slot.student_id is None
    again = runner.invoke(args=["remove-sample", "--yes"])
    assert again.exit_code != 0 and "no sample accounts" in again.output
