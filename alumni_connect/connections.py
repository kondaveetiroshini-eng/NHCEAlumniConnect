from flask import Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user

from alumni_connect.access import member_required, role_required
from alumni_connect.directory import listed_alumni
from alumni_connect.extensions import db
from alumni_connect.forms import ConnectForm, MessageForm
from alumni_connect.models import Connection, Message, User, utcnow
from alumni_connect.notifications import hub, notify

bp = Blueprint("connections", __name__, url_prefix="/connections")


@bp.app_context_processor
def pending_request_count():
    """Badge count of requests an alumni has not answered yet."""
    count = 0
    if current_user.is_authenticated and current_user.role == "alumni" and current_user.is_approved:
        count = db.session.scalar(db.select(db.func.count(Connection.id)).where(
            Connection.alumni_id == current_user.id, Connection.status == "pending"))
    return {"pending_requests": count}


def own_connection_or_404(connection_id):
    """Only the student and alumni in a connection may see it, not even admins."""
    item = db.get_or_404(Connection, connection_id)
    if not item.includes(current_user):
        abort(404)
    return item


@bp.get("/")
@member_required
def index():
    if current_user.role == "admin":
        abort(403)
    column = Connection.alumni_id if current_user.role == "alumni" else Connection.student_id
    items = db.session.scalars(db.select(Connection).where(column == current_user.id)
                              .order_by(Connection.created_at.desc())).all()
    grouped = {status: [item for item in items if item.status == status]
               for status in ("pending", "accepted", "declined")}
    return render_template("connections/index.html", **grouped)


@bp.post("/request/<int:alumni_id>")
@role_required("student")
def request_connection(alumni_id):
    if db.session.scalar(listed_alumni().where(User.id == alumni_id)) is None:
        abort(404)
    form = ConnectForm()
    if not form.validate_on_submit():
        flash("Please write a short introduction (up to 500 characters) before sending.")
    elif db.session.scalar(db.select(Connection).filter_by(student_id=current_user.id, alumni_id=alumni_id)):
        flash("You have already sent a request to this alumni.")
    else:
        alumnus = db.session.get(User, alumni_id)
        db.session.add(Connection(student_id=current_user.id, alumni_id=alumni_id, note=form.note.data.strip()))
        notify(alumnus, "request", f"{current_user.name} wants to connect with you", url_for("connections.index"),
               email_subject="New connection request",
               email_body=f"{current_user.name} sent you a connection request:\n\n\"{form.note.data.strip()}\"")
        db.session.commit()
        flash("Request sent. You can message each other once the alumni accepts.")
    return redirect(url_for("directory.detail", user_id=alumni_id))


def respond(connection_id, status):
    item = own_connection_or_404(connection_id)
    if item.alumni_id != current_user.id or item.status != "pending":
        abort(400)
    item.status = status
    item.responded_at = utcnow()
    if status == "accepted":
        notify(item.student, "accepted", f"{current_user.name} accepted your connection request. Say hello!",
               url_for("connections.conversation", connection_id=item.id), email_subject="Connection accepted")
    else:
        notify(item.student, "declined", f"{current_user.name} declined your connection request",
               url_for("directory.index"), email_subject="Connection request update",
               email_body=f"{current_user.name} isn't able to connect right now. Try another recommended mentor "
                          "or ask your question in the forum.")
    db.session.commit()
    return item


@bp.post("/<int:connection_id>/accept")
@role_required("alumni")
def accept(connection_id):
    item = respond(connection_id, "accepted")
    flash(f"You are now connected with {item.student.name}.")
    return redirect(url_for("connections.conversation", connection_id=item.id))


@bp.post("/<int:connection_id>/decline")
@role_required("alumni")
def decline(connection_id):
    item = respond(connection_id, "declined")
    flash(f"Request from {item.student.name} declined.")
    return redirect(url_for("connections.index"))


@bp.get("/<int:connection_id>")
@member_required
def conversation(connection_id):
    item = own_connection_or_404(connection_id)
    if item.status != "accepted":
        flash("Private messages open once the alumni accepts the request.")
        return redirect(url_for("connections.index"))
    return render_template("connections/conversation.html", connection=item,
                           other=item.other_person(current_user), form=MessageForm())


def wants_json():
    return request.headers.get("X-Requested-With") == "fetch"


@bp.post("/<int:connection_id>/messages")
@member_required
def send_message(connection_id):
    item = own_connection_or_404(connection_id)
    if item.status != "accepted":
        abort(400)
    form = MessageForm()
    if form.validate_on_submit():
        message = Message(connection_id=item.id, sender_id=current_user.id, body=form.body.data.strip())
        db.session.add(message)
        other = item.other_person(current_user)
        notify(other, "message", f"New message from {current_user.name}",
               url_for("connections.conversation", connection_id=item.id, _anchor="latest"))
        db.session.commit()
        event = {"type": "message", "connection_id": item.id, "id": message.id, "sender_id": current_user.id,
                 "sender": current_user.name, "body": message.body,
                 "time": current_app.jinja_env.filters["local"](message.created_at, "%d %b %Y, %H:%M")}
        for user_id in (item.student_id, item.alumni_id):
            hub.publish(user_id, event)
        if wants_json():
            return jsonify(ok=True, id=message.id), 201
        return redirect(url_for("connections.conversation", connection_id=item.id, _anchor="latest"))
    if wants_json():
        return jsonify(ok=False, error="Write a message (up to 2000 characters)."), 422
    return render_template("connections/conversation.html", connection=item,
                           other=item.other_person(current_user), form=form), 422
