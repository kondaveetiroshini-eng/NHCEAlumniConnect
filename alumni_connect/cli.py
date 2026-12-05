import click
from datetime import timedelta

from flask.cli import with_appcontext
from sqlalchemy import text
from wtforms.validators import ValidationError

from alumni_connect.extensions import db
from alumni_connect.forms import normalize_email
from alumni_connect.models import (Answer, AnswerVote, Connection, Department, Event, EventRSVP, Job, MentorSlot,
                                   Message, Notification, PredictionLog, Profile, Question, User, utcnow)

SAMPLE_DEPARTMENTS = ("Computer Science and Engineering", "Electronics and Communication Engineering",
                      "Information Science and Engineering", "Mechanical Engineering")
# Fictional people and companies; LinkedIn links are left empty so nothing points to a real person.
SAMPLE_ALUMNI = (
    ("Asha Rao (Sample)", 0, 2016, "Sample Software Co.", "Senior Software Engineer", "Python, Cloud, System design", True),
    ("Vikram Shetty (Sample)", 1, 2015, "Sample Devices Ltd.", "Embedded Systems Lead", "Embedded C, IoT, PCB design", True),
    ("Meera Iyer (Sample)", 2, 2018, "Sample Analytics Pvt. Ltd.", "Data Scientist", "Python, Machine learning, SQL", True),
    ("Rahul Menon (Sample)", 3, 2014, "Sample Motors", "Design Engineer", "CAD, Manufacturing, Six Sigma", False),
    ("Divya Nair (Sample)", 0, 2019, "Sample Fintech", "Product Manager", "Product strategy, Agile, UX", True),
)
SAMPLE_STUDENTS = (
    ("Karthik Reddy (Sample)", 0, 2027, "Python, Web development, Git"),
    ("Priya Kulkarni (Sample)", 2, 2026, "SQL, Data analysis, Excel"),
    ("Sneha Patil (Sample)", 1, 2027, "Embedded C, Arduino, Circuit design"),
)
# Replies are (alumni index, text) or ("asker", text) for the student's own follow-up.
SAMPLE_QUESTIONS = (
    (0, "Careers", "How should I prepare for software engineering interviews?",
     "I am in my third year. Which topics should I focus on, and how many months does preparation usually take?",
     ((0, "Start with data structures and practise one problem a day. Three to four months of steady practice is enough "
          "for most people. Also build one project you can explain in depth."),
      ("asker", "Thank you! Should I practise in Python or Java?"),
      (0, "Use the language you know best. Interviewers care about clear logic more than the language. "
          "Python is fine and quicker to write."),
      (4, "One more tip: practise explaining your thinking aloud. Mock interviews with friends helped me a lot."),
      ("asker", "That is really helpful. I will start mock interviews with my classmates this week."))),
    (1, "Higher studies", "Is a master's degree useful for a data science career?",
     "Should I work for a few years first, or apply for a master's degree straight after graduation?",
     ((2, "Working first helped me choose a specialisation. Many teams value project experience as much as a degree."),
      ("asker", "Did you need to take any entrance exams when you applied later?"),
      (2, "Yes, I took the GRE after two years of work. Work experience also made my application stronger. "
          "I am open to mentoring, so feel free to connect with me on LinkedIn."))),
    (2, "Internships", "How can an electronics student get an IoT internship?",
     "I like working with Arduino. What should I learn so companies take me seriously for an IoT internship?",
     ((1, "Build two or three small IoT projects end to end, for example a sensor that sends data to a phone. "
          "Put the code and photos online and mention them in your resume."),
      ("asker", "Thank you, sir. Should I learn a cloud platform as well?"),
      (1, "Basic knowledge of one cloud IoT service is a plus, but strong embedded C and debugging skills matter most."))),
    (0, "Internships", "How do I find an internship in my second year?",
     "Most internships ask for experience. Where can a second-year student start?", ()),
    (1, "Projects", "What final-year project ideas are good for analytics roles?",
     "I want a project that shows real data skills. Any suggestions?", ()),
)


@click.command("check-db")
@with_appcontext
def check_db():
    """Check that the app can reach the database."""
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:
        raise click.ClickException("Could not connect to the database. Check that MySQL is running "
                                   "and the .env settings are correct.") from None
    click.echo("Database connection check passed.")


def prompt_password(label="Password"):
    password = click.prompt(label, hide_input=True, confirmation_prompt=True)
    if len(password) < 8:
        raise click.ClickException("Use at least 8 characters.")
    return password


@click.command("create-admin")
@with_appcontext
def create_admin():
    """Create an administrator account (password typed privately)."""
    try:
        email = normalize_email(click.prompt("Admin email"))
    except ValidationError as error:
        raise click.ClickException(str(error)) from None
    if db.session.scalar(db.select(User).filter_by(email=email)):
        raise click.ClickException("An account with this email already exists.")
    admin = User(email=email, role="admin", is_approved=True)
    admin.set_password(prompt_password())
    db.session.add(admin)
    db.session.commit()
    click.echo("Administrator created. Sign in at /admin/login.")


@click.command("reset-password")
@click.option("--email", required=True)
@with_appcontext
def reset_password(email):
    """Set a new password for any account (password typed privately)."""
    user = db.session.scalar(db.select(User).filter_by(email=email.strip().lower()))
    if user is None:
        raise click.ClickException("No account with that email.")
    user.set_password(prompt_password("New password"))
    db.session.commit()
    click.echo("Password updated.")


@click.command("seed-sample")
@with_appcontext
def seed_sample():
    """Add clearly labelled fictional data for demonstrations. Never deletes anything."""
    if db.session.scalar(db.select(User).filter_by(is_sample=True)):
        raise click.ClickException("Sample data is already loaded. Nothing was changed.")
    password = prompt_password("Password for all sample accounts")

    departments = []
    for name in SAMPLE_DEPARTMENTS:
        department = db.session.scalar(db.select(Department).filter_by(name=name))
        if department is None:
            department = Department(name=name)
            db.session.add(department)
        departments.append(department)

    taken = set(db.session.scalars(db.select(User.email)))

    def sample_user(role, profile):
        number = 1
        while f"sample.{role}{number}@example.com" in taken:
            number += 1
        email = f"sample.{role}{number}@example.com"
        taken.add(email)
        user = User(email=email, role=role, is_approved=True, is_sample=True)
        user.set_password(password)
        user.profile = profile
        db.session.add(user)
        return user

    alumni = [sample_user("alumni", Profile(
        full_name=name, department=departments[dept], graduation_year=year, company=company,
        job_title=title, skills=skills, open_to_mentoring=mentoring,
        bio="Fictional sample profile for demonstration only."))
        for name, dept, year, company, title, skills, mentoring in SAMPLE_ALUMNI]
    students = [sample_user("student", Profile(
        full_name=name, department=departments[dept], graduation_year=year, skills=skills,
        bio="Fictional sample profile for demonstration only."))
        for name, dept, year, skills in SAMPLE_STUDENTS]

    posted = utcnow() - timedelta(days=len(SAMPLE_QUESTIONS) * 2)
    for student, topic, title, body, replies in SAMPLE_QUESTIONS:
        posted += timedelta(days=2)
        asker = students[student]
        question = Question(author=asker, topic=topic, title=title, body=body, created_at=posted)
        db.session.add(question)
        for step, (author, reply) in enumerate(replies, 1):
            db.session.add(Answer(question=question, author=asker if author == "asker" else alumni[author],
                                  body=reply, created_at=posted + timedelta(hours=3 * step)))
    add_sample_connections(students, alumni)
    db.session.commit()
    click.echo(f"Added {len(alumni)} sample alumni, {len(students)} sample students, "
               f"{len(SAMPLE_QUESTIONS)} sample questions with conversations and sample connections.")
    for user in alumni + students:
        click.echo(f"  {user.role:8} {user.email:32} {user.profile.full_name}")


def add_sample_connections(students, alumni):
    """One accepted private conversation and one request still waiting for the alumni."""
    started = utcnow() - timedelta(days=3)
    accepted = Connection(student=students[0], alumni=alumni[0], status="accepted", created_at=started,
                          responded_at=started + timedelta(hours=2),
                          note="Hello, I read your forum answer about interviews. Could you guide me on my resume?")
    db.session.add(accepted)
    for step, (sender, body) in enumerate((
            (alumni[0], "Happy to help. Send me a short summary of your projects and I will suggest changes."),
            (students[0], "Thank you! My main project is a student attendance web app built with Python and Flask."),
            (alumni[0], "Good project. Mention the number of users and one problem you solved. Keep the resume to one page."),
    ), 1):
        db.session.add(Message(connection=accepted, sender=sender, body=body,
                               created_at=started + timedelta(hours=2 + step)))
    db.session.add(Connection(student=students[2], alumni=alumni[1], created_at=utcnow() - timedelta(hours=5),
                              note="Hello sir, I am interested in IoT. Could you suggest a first project for my resume?"))


SAMPLE_JOBS = (
    (0, "Python Developer Intern (Sample)", "Sample Software Co.", "Internship", "Bengaluru", "Python, Git, SQL",
     "Fictional sample opening. Work with the backend team on internal tools for 3 months."),
    (2, "Junior Data Analyst (Sample)", "Sample Analytics Pvt. Ltd.", "Job", "Remote", "SQL, Excel, Data analysis",
     "Fictional sample opening. Build dashboards and clean data for client projects."),
    (1, "IoT Firmware Intern (Sample)", "Sample Devices Ltd.", "Internship", "Mysuru", "Embedded C, Arduino, IoT",
     "Fictional sample opening. Help test sensor firmware on real devices."),
)
SAMPLE_EVENTS = (
    (0, "Cracking your first tech interview (Sample)", 5, 18, "Online",
     "Fictional sample event. A 45-minute talk with live Q&A on interview preparation."),
    (2, "Data careers: Q&A with alumni (Sample)", 12, 17, "Seminar Hall 2",
     "Fictional sample event. Ask anything about analytics and data science roles."),
)


@click.command("seed-sample-extras")
@with_appcontext
def seed_sample_extras():
    """Add fictional sample jobs and events posted by the sample alumni. Never deletes anything."""
    alumni = db.session.scalars(db.select(User).filter_by(is_sample=True, role="alumni").order_by(User.id)).all()
    if len(alumni) < 3:
        raise click.ClickException("Run seed-sample first.")
    if db.session.scalar(db.select(Job).where(Job.title.like("%(Sample)"))):
        raise click.ClickException("Sample jobs and events are already loaded. Nothing was changed.")
    for poster, title, company, kind, location, skills, description in SAMPLE_JOBS:
        db.session.add(Job(poster_id=alumni[poster].id, title=title, company=company, kind=kind, location=location,
                           skills=skills, description=description))
    today = utcnow().replace(minute=0, second=0, microsecond=0)
    for host, title, days, hour_ist, location, description in SAMPLE_EVENTS:
        # hour_ist is India time; stored as UTC (IST is UTC+5:30).
        starts = (today + timedelta(days=days)).replace(hour=hour_ist) - timedelta(hours=5, minutes=30)
        db.session.add(Event(host_id=alumni[host].id, title=title, starts_at=starts, location=location,
                             description=description, capacity=50))
    db.session.commit()
    click.echo(f"Added {len(SAMPLE_JOBS)} sample jobs and {len(SAMPLE_EVENTS)} sample events.")


@click.command("remove-sample")
@click.option("--yes", is_flag=True, help="Don't ask for confirmation.")
@with_appcontext
def remove_sample(yes):
    """Delete every sample account and everything it posted. Take a backup first (scripts/db_backup.py)."""
    ids = list(db.session.scalars(db.select(User.id).filter_by(is_sample=True)))
    if not ids:
        raise click.ClickException("There are no sample accounts. Nothing was changed.")
    if not yes:
        click.confirm(f"Delete {len(ids)} sample accounts and all their posts, chats, jobs, events and sessions?",
                      abort=True)
    delete, update = db.delete, db.update
    ids_of = lambda statement: list(db.session.scalars(statement))  # noqa: E731 - MySQL can't delete from a table it reads
    question_ids = ids_of(db.select(Question.id).where(Question.author_id.in_(ids)))
    answer_ids = ids_of(db.select(Answer.id).where(Answer.author_id.in_(ids) | Answer.question_id.in_(question_ids)))
    connection_ids = ids_of(db.select(Connection.id).where(Connection.student_id.in_(ids) | Connection.alumni_id.in_(ids)))
    event_ids = ids_of(db.select(Event.id).where(Event.host_id.in_(ids)))
    photos = [name for name in db.session.scalars(db.select(Profile.photo).where(Profile.user_id.in_(ids))) if name]
    counts = {}
    for label, statement in (
            ("votes", delete(AnswerVote).where(AnswerVote.user_id.in_(ids) | AnswerVote.answer_id.in_(answer_ids))),
            ("answers", delete(Answer).where(Answer.id.in_(answer_ids))),
            ("questions", delete(Question).where(Question.id.in_(question_ids))),
            ("messages", delete(Message).where(Message.connection_id.in_(connection_ids) | Message.sender_id.in_(ids))),
            ("connections", delete(Connection).where(Connection.id.in_(connection_ids))),
            ("RSVPs", delete(EventRSVP).where(EventRSVP.user_id.in_(ids) | EventRSVP.event_id.in_(event_ids))),
            ("events", delete(Event).where(Event.id.in_(event_ids))),
            ("jobs", delete(Job).where(Job.poster_id.in_(ids))),
            ("session slots", delete(MentorSlot).where(MentorSlot.alumni_id.in_(ids))),
            ("notifications", delete(Notification).where(Notification.user_id.in_(ids)))):
        counts[label] = db.session.execute(statement.execution_options(synchronize_session=False)).rowcount
    # Real alumni's times booked by a sample student go back on offer.
    db.session.execute(update(MentorSlot).where(MentorSlot.student_id.in_(ids)).values(
        status="open", student_id=None, topic="", booked_at=None))
    db.session.execute(update(PredictionLog).where(PredictionLog.user_id.in_(ids)).values(user_id=None))
    db.session.execute(delete(Profile).where(Profile.user_id.in_(ids)))
    db.session.execute(delete(User).where(User.id.in_(ids)))
    db.session.commit()
    from flask import current_app
    from pathlib import Path
    folder = Path(current_app.config.get("UPLOAD_FOLDER") or Path(current_app.instance_path) / "uploads") / "avatars"
    for name in photos:
        (folder / name).unlink(missing_ok=True)
    click.echo(f"Removed {len(ids)} sample accounts and: " + ", ".join(f"{n} {label}" for label, n in counts.items()))


@click.command("send-test-email")
@click.argument("to")
@with_appcontext
def send_test_email(to):
    """Send one email now and show any error (checks the MAIL_* settings in .env)."""
    import smtplib
    from flask import current_app
    from alumni_connect.mail import build_message, deliver, mail_settings, site_url
    if not current_app.config.get("MAIL_SERVER"):
        raise click.ClickException("MAIL_SERVER is not set in .env, so emails are only saved to instance/outbox.")
    message = build_message(to, "NHCE Alumni Connect test email",
                            f"Email is working. Password-reset links will point to {site_url('/')}")
    try:
        deliver(mail_settings(), message)
    except smtplib.SMTPAuthenticationError:
        raise click.ClickException("Gmail refused the login. Use a 16-letter App password, not your normal "
                                   "password, and check MAIL_USERNAME.") from None
    except (OSError, smtplib.SMTPException) as error:
        raise click.ClickException(f"Sending failed: {error}") from None
    click.echo(f"Test email sent to {to}.")


def register_commands(app):
    for command in (check_db, create_admin, reset_password, seed_sample, seed_sample_extras, remove_sample,
                    send_test_email):
        app.cli.add_command(command)
