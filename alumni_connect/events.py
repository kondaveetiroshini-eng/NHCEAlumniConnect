from datetime import timedelta, timezone

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from alumni_connect import INDIA
from alumni_connect.access import member_required
from alumni_connect.extensions import db
from alumni_connect.forms import EventForm
from alumni_connect.models import Event, EventRSVP, utcnow
from alumni_connect.notifications import notify

bp = Blueprint("events", __name__, url_prefix="/events")


def to_utc(local_value):
    """The form gives a naive India time; the database keeps naive UTC."""
    return local_value.replace(tzinfo=INDIA).astimezone(timezone.utc).replace(tzinfo=None)


def to_local(utc_value):
    return utc_value.replace(tzinfo=timezone.utc).astimezone(INDIA).replace(tzinfo=None)


def can_host():
    return current_user.role in ("alumni", "admin")


def can_manage(event):
    return current_user.role == "admin" or event.host_id == current_user.id


def my_rsvp(event):
    return next((rsvp for rsvp in event.rsvps if rsvp.user_id == current_user.id), None)


@bp.get("/")
@member_required
def index():
    past = request.args.get("past") == "1"
    # Events stay under "Upcoming" until 3 hours after they start.
    cutoff = utcnow() - timedelta(hours=3)
    query = db.select(Event).where(Event.starts_at < cutoff if past else Event.starts_at >= cutoff)
    query = query.order_by(Event.starts_at.desc() if past else Event.starts_at)
    page = db.paginate(query, per_page=20, error_out=False)
    going = {rsvp.event_id for rsvp in db.session.scalars(
        db.select(EventRSVP).where(EventRSVP.user_id == current_user.id))}
    return render_template("events/index.html", page=page, past=past, going=going, can_host=can_host())


@bp.get("/<int:event_id>")
@member_required
def detail(event_id):
    event = db.get_or_404(Event, event_id)
    rsvp = my_rsvp(event)
    full = event.capacity is not None and len(event.rsvps) >= event.capacity
    return render_template("events/detail.html", event=event, rsvp=rsvp, full=full, can_manage=can_manage(event),
                           is_past=event.starts_at < utcnow())


@bp.route("/new", methods=["GET", "POST"])
@member_required
def create():
    if not can_host():
        abort(403)
    form = EventForm()
    if form.validate_on_submit():
        if to_utc(form.starts_at.data) < utcnow():
            form.starts_at.errors.append("Choose a time in the future.")
        else:
            event = Event(host_id=current_user.id, title=form.title.data.strip(), description=form.description.data.strip(),
                          starts_at=to_utc(form.starts_at.data), location=form.location.data.strip(),
                          join_url=form.join_url.data, capacity=form.capacity.data)
            db.session.add(event)
            db.session.commit()
            flash("Event created. Share it in the forum so students see it.")
            return redirect(url_for("events.detail", event_id=event.id))
    return render_template("events/form.html", form=form, title="Host an event")


@bp.route("/<int:event_id>/edit", methods=["GET", "POST"])
@member_required
def edit(event_id):
    event = db.get_or_404(Event, event_id)
    if not can_manage(event):
        abort(403)
    form = EventForm(obj=event)
    if request.method == "GET":
        form.starts_at.data = to_local(event.starts_at)
    if form.validate_on_submit():
        event.title, event.description = form.title.data.strip(), form.description.data.strip()
        event.starts_at, event.location = to_utc(form.starts_at.data), form.location.data.strip()
        event.join_url, event.capacity = form.join_url.data, form.capacity.data
        for rsvp in event.rsvps:
            if rsvp.user_id != current_user.id:
                notify(rsvp.user, "event", f"Event updated: {event.title}", url_for("events.detail", event_id=event.id))
        db.session.commit()
        flash("Event updated. Everyone who RSVP'd was notified.")
        return redirect(url_for("events.detail", event_id=event.id))
    return render_template("events/form.html", form=form, title="Edit event")


@bp.post("/<int:event_id>/cancel")
@member_required
def cancel(event_id):
    event = db.get_or_404(Event, event_id)
    if not can_manage(event) or event.is_cancelled:
        abort(403)
    event.is_cancelled = True
    for rsvp in event.rsvps:
        notify(rsvp.user, "event", f"Event cancelled: {event.title}", url_for("events.detail", event_id=event.id),
               email_subject=f"Cancelled: {event.title}")
    db.session.commit()
    flash("Event cancelled. Everyone who RSVP'd was told.")
    return redirect(url_for("events.detail", event_id=event.id))


@bp.post("/<int:event_id>/rsvp")
@member_required
def rsvp(event_id):
    event = db.get_or_404(Event, event_id)
    if current_user.role == "admin" or event.is_cancelled or event.starts_at < utcnow():
        abort(400)
    existing = my_rsvp(event)
    if existing:
        db.session.delete(existing)
        flash("You're no longer going.")
    elif event.capacity is not None and len(event.rsvps) >= event.capacity:
        flash("Sorry, this event is full.")
    else:
        db.session.add(EventRSVP(event_id=event.id, user_id=current_user.id))
        if event.host_id != current_user.id:
            notify(event.host, "rsvp", f"{current_user.name} is coming to {event.title}",
                   url_for("events.detail", event_id=event.id))
        flash("You're going! It's on your list under Events.")
    db.session.commit()
    return redirect(url_for("events.detail", event_id=event.id))
