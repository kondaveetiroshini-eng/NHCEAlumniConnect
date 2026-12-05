"""Home feed after signing in: what's new on the site plus personal suggestions."""

from flask import Blueprint, current_app, redirect, render_template, url_for
from flask_login import current_user

from alumni_connect.access import member_required
from alumni_connect.directory import listed_alumni
from alumni_connect.extensions import db
from alumni_connect.matching import job_fit, questions_for, top_alumni
from alumni_connect.models import Answer, Connection, Event, Job, MentorSlot, Question, User, utcnow

bp = Blueprint("feed", __name__, url_prefix="/feed")


def recent_activity(limit=20):
    local = current_app.jinja_env.filters["local"]
    items = []
    for question in db.session.scalars(db.select(Question).where(Question.is_hidden.is_(False))
                                       .order_by(Question.created_at.desc()).limit(8)):
        items.append(("question", question.created_at, f"{question.author.name} asked: {question.title}",
                      url_for("forum.question", question_id=question.id)))
    answers = db.select(Answer).join(Question).join(User, Answer.author_id == User.id).where(
        Answer.is_hidden.is_(False), Question.is_hidden.is_(False), User.role == "alumni")
    for answer in db.session.scalars(answers.order_by(Answer.created_at.desc()).limit(8)):
        verb = "'s answer helped on" if answer.is_accepted else " answered"
        items.append(("answer", answer.created_at, f"{answer.author.name}{verb} \"{answer.question.title}\"",
                      url_for("forum.question", question_id=answer.question_id, _anchor=f"answer-{answer.id}")))
    for job in db.session.scalars(db.select(Job).where(Job.is_hidden.is_(False), Job.is_open.is_(True))
                                  .order_by(Job.created_at.desc()).limit(5)):
        article = "an" if job.kind.lower().startswith("i") else "a"
        items.append(("job", job.created_at, f"{job.poster.name} shared {article} {job.kind.lower()}: {job.title} at "
                      f"{job.company}", url_for("jobs.detail", job_id=job.id)))
    for event in db.session.scalars(db.select(Event).where(Event.is_cancelled.is_(False), Event.starts_at >= utcnow())
                                    .order_by(Event.created_at.desc()).limit(5)):
        items.append(("event", event.created_at, f"{event.host.name} is hosting \"{event.title}\" on "
                      f"{local(event.starts_at, '%d %b, %H:%M')}", url_for("events.detail", event_id=event.id)))
    for alumnus in db.session.scalars(listed_alumni().order_by(User.created_at.desc()).limit(5)):
        items.append(("member", alumnus.user.created_at, f"{alumnus.full_name} joined as alumni"
                      f"{' (' + alumnus.job_title + ')' if alumnus.job_title else ''}",
                      url_for("directory.detail", user_id=alumnus.user_id)))
    items.sort(key=lambda item: item[1], reverse=True)
    return [{"kind": kind, "when": when, "text": text, "url": url} for kind, when, text, url in items[:limit]]


def personal():
    profile = current_user.profile
    data = {}
    if current_user.role == "student":
        if profile.skills.strip():
            data["matches"] = top_alumni(profile, db.session.scalars(listed_alumni().limit(500)).all(), limit=3)
            jobs = db.session.scalars(db.select(Job).where(Job.is_hidden.is_(False), Job.is_open.is_(True))
                                      .order_by(Job.created_at.desc()).limit(100)).all()
            fits = sorted(((job_fit(profile, job), job) for job in jobs), key=lambda item: -item[0][0])
            data["jobs"] = [(fit, job) for fit, job in fits if fit[0] > 0][:3]
        data["sessions"] = db.session.scalars(db.select(MentorSlot).where(
            MentorSlot.student_id == current_user.id, MentorSlot.status == "booked",
            MentorSlot.starts_at >= utcnow()).order_by(MentorSlot.starts_at)).all()
    else:
        data["questions"] = questions_for(profile, limit=3)
        data["sessions"] = db.session.scalars(db.select(MentorSlot).where(
            MentorSlot.alumni_id == current_user.id, MentorSlot.status == "booked",
            MentorSlot.starts_at >= utcnow()).order_by(MentorSlot.starts_at)).all()
        data["requests"] = db.session.scalar(db.select(db.func.count(Connection.id)).where(
            Connection.alumni_id == current_user.id, Connection.status == "pending"))
    return data


@bp.get("/")
@member_required
def index():
    if current_user.role == "admin":
        return redirect(url_for("admin.dashboard"))
    return render_template("feed/index.html", activity=recent_activity(), mine=personal())
