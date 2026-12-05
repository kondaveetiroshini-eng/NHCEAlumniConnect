"""Mentorship sessions: alumni offer time slots, students book one with a topic, both get calendar invites."""

from datetime import timedelta

from flask import Blueprint, abort, current_app, flash, redirect, render_template, url_for
from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import DateTimeLocalField, IntegerField, StringField, SubmitField
from wtforms.validators import InputRequired, Length, NumberRange

from alumni_connect.access import member_required, role_required
from alumni_connect.directory import listed_alumni
from alumni_connect.events import to_utc
from alumni_connect.extensions import db
from alumni_connect.forms import check_https_url
from alumni_connect.mail import send_email, site_url
from alumni_connect.matching import similarity
from alumni_connect.models import MentorSlot, Profile, User, utcnow
from alumni_connect.notifications import notify

bp = Blueprint("sessions", __name__, url_prefix="/sessions")
MAX_OPEN_SLOTS = 30
MAX_STUDENT_BOOKINGS = 3


class SlotForm(FlaskForm):
    starts_at = DateTimeLocalField("Starts at (India time)", format="%Y-%m-%dT%H:%M", validators=[InputRequired()])
    duration_minutes = IntegerField("Length (minutes)", default=30, validators=[InputRequired(), NumberRange(15, 120)])
    place = StringField("Where", validators=[Length(max=200)], description="For example: Online, or Cafeteria.")
    meet_url = StringField("Meeting link", validators=[Length(max=300), check_https_url],
                           description="Optional https:// link, shown only to the student who books.")
    submit = SubmitField("Offer this time")


class BookForm(FlaskForm):
    topic = StringField("What would you like to talk about?", validators=[InputRequired(), Length(max=300)])
    submit = SubmitField("Book this session")


def ics_text(value):
    return str(value).replace("\\", "\\\\").replace(";", r"\;").replace(",", r"\,").replace("\n", r"\n")


def calendar_invite(slot):
    stamp = "%Y%m%dT%H%M%SZ"
    ends = slot.starts_at + timedelta(minutes=slot.duration_minutes)
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//NHCE Alumni Connect//Mentoring//EN", "METHOD:PUBLISH",
             "BEGIN:VEVENT", f"UID:mentor-slot-{slot.id}@alumni-connect", f"DTSTAMP:{utcnow().strftime(stamp)}",
             f"DTSTART:{slot.starts_at.strftime(stamp)}", f"DTEND:{ends.strftime(stamp)}",
             f"SUMMARY:{ics_text(f'Mentoring: {slot.student.name} and {slot.alumni.name}')}",
             f"DESCRIPTION:{ics_text(f'Topic: {slot.topic}')}",
             f"LOCATION:{ics_text(slot.meet_url or slot.place or 'Online')}", "END:VEVENT", "END:VCALENDAR"]
    return ("mentoring-session.ics", "\r\n".join(lines).encode(), "text", "calendar")


def upcoming(query):
    return query.where(MentorSlot.starts_at >= utcnow()).order_by(MentorSlot.starts_at)


@bp.get("/")
@member_required
def index():
    if current_user.role == "admin":
        abort(403)
    if current_user.role == "alumni":
        slots = db.session.scalars(upcoming(db.select(MentorSlot).where(
            MentorSlot.alumni_id == current_user.id, MentorSlot.status != "cancelled"))).all()
        return render_template("sessions/alumni.html", slots=slots, form=SlotForm())
    bookings = db.session.scalars(upcoming(db.select(MentorSlot).where(
        MentorSlot.student_id == current_user.id, MentorSlot.status == "booked"))).all()
    open_slots = db.session.scalars(upcoming(db.select(MentorSlot).where(
        MentorSlot.status == "open", MentorSlot.alumni_id.in_(listed_alumni().with_only_columns(Profile.user_id))))
        .limit(200)).all()
    # Show the most similar mentors first, then the soonest times.
    scores = {}
    for slot in open_slots:
        if slot.alumni_id not in scores and slot.alumni.profile:
            scores[slot.alumni_id] = similarity(current_user.profile, slot.alumni.profile)["score"]
    open_slots.sort(key=lambda slot: (-scores.get(slot.alumni_id, 0), slot.starts_at))
    return render_template("sessions/student.html", bookings=bookings, open_slots=open_slots[:30], scores=scores,
                           form=BookForm())


@bp.post("/slots")
@role_required("alumni")
def create_slot():
    form = SlotForm()
    if not form.validate_on_submit():
        flash("Check the session details: " + "; ".join(e for errors in form.errors.values() for e in errors))
        return redirect(url_for("sessions.index"))
    starts = to_utc(form.starts_at.data)
    if starts < utcnow() + timedelta(minutes=30):
        flash("Choose a time at least 30 minutes from now.")
        return redirect(url_for("sessions.index"))
    open_count = db.session.scalar(db.select(db.func.count(MentorSlot.id)).where(
        MentorSlot.alumni_id == current_user.id, MentorSlot.status == "open", MentorSlot.starts_at >= utcnow()))
    if open_count >= MAX_OPEN_SLOTS:
        flash(f"You can offer up to {MAX_OPEN_SLOTS} open times at once.")
        return redirect(url_for("sessions.index"))
    db.session.add(MentorSlot(alumni_id=current_user.id, starts_at=starts, duration_minutes=form.duration_minutes.data,
                              place=form.place.data.strip(), meet_url=form.meet_url.data))
    db.session.commit()
    flash("Time offered. Students can book it from Sessions or your profile.")
    return redirect(url_for("sessions.index"))


@bp.post("/<int:slot_id>/book")
@role_required("student")
def book(slot_id):
    slot = db.get_or_404(MentorSlot, slot_id)
    back = url_for("sessions.index")
    form = BookForm()
    if not form.validate_on_submit():
        flash("Add a short topic (up to 300 characters) so the alumnus can prepare.")
        return redirect(back)
    if slot.status != "open" or slot.starts_at < utcnow() or not slot.alumni.is_active:
        flash("Sorry, that time is no longer available.")
        return redirect(back)
    booked = db.session.scalar(db.select(db.func.count(MentorSlot.id)).where(
        MentorSlot.student_id == current_user.id, MentorSlot.status == "booked", MentorSlot.starts_at >= utcnow()))
    if booked >= MAX_STUDENT_BOOKINGS:
        flash(f"You can have up to {MAX_STUDENT_BOOKINGS} upcoming sessions. Cancel one to book another.")
        return redirect(back)
    slot.status, slot.student_id, slot.topic, slot.booked_at = "booked", current_user.id, form.topic.data.strip(), utcnow()
    db.session.flush()
    when = current_app.jinja_env.filters["local"](slot.starts_at, "%d %b %Y, %H:%M") + " India time"
    invite = calendar_invite(slot)
    notify(slot.alumni, "session", f"{current_user.name} booked a mentoring session: \"{slot.topic}\"",
           url_for("sessions.index"))
    send_email(slot.alumni.email, "New mentoring session booked",
               f"{current_user.name} booked your mentoring time ({when}, "
               f"{slot.duration_minutes} min).\nTopic: {slot.topic}\n\nSee it: {site_url(url_for('sessions.index'))}",
               attachments=[invite])
    send_email(current_user.email, "Your mentoring session is booked",
               f"You're booked with {slot.alumni.name} ({when}, {slot.duration_minutes} min).\n"
               f"Topic: {slot.topic}\n\nSee it: {site_url(url_for('sessions.index'))}", attachments=[invite])
    db.session.commit()
    flash(f"Booked! {slot.alumni.name} has been notified and you both got a calendar invite by email.")
    return redirect(back)


@bp.post("/<int:slot_id>/cancel")
@member_required
def cancel(slot_id):
    slot = db.get_or_404(MentorSlot, slot_id)
    if current_user.id == slot.alumni_id:
        if slot.status == "booked":
            notify(slot.student, "session", f"{current_user.name} had to cancel your mentoring session",
                   url_for("sessions.index"), email_subject="Mentoring session cancelled")
        slot.status = "cancelled"
        flash("Session time removed.")
    elif current_user.id == slot.student_id and slot.status == "booked":
        notify(slot.alumni, "session", f"{current_user.name} cancelled their mentoring session",
               url_for("sessions.index"), email_subject="Mentoring session cancelled")
        # The time goes back on offer for other students.
        slot.status, slot.student_id, slot.topic, slot.booked_at = "open", None, "", None
        flash("Booking cancelled.")
    else:
        abort(403)
    db.session.commit()
    return redirect(url_for("sessions.index"))


def open_slots_for(alumni_id):
    return db.session.scalars(upcoming(db.select(MentorSlot).where(
        MentorSlot.alumni_id == alumni_id, MentorSlot.status == "open")).limit(10)).all()
