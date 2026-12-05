"""In-app notifications, optional emails, and the live WebSocket channel (/ws).

The live hub keeps one queue per open browser tab in this process. That suits the single
Flask process this app runs as; several processes would need a shared broker such as Redis.
"""

import json
import logging
import queue
import threading
from collections import defaultdict
from urllib.parse import urlsplit

from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from alumni_connect import allowed_hosts
from alumni_connect.extensions import db, sock
from alumni_connect.mail import send_email, site_url
from alumni_connect.models import Notification

bp = Blueprint("notifications", __name__, url_prefix="/notifications")
log = logging.getLogger(__name__)
PING_SECONDS = 25


class LiveHub:
    def __init__(self):
        self._lock = threading.Lock()
        self._queues = defaultdict(set)

    def subscribe(self, user_id):
        inbox = queue.Queue(maxsize=100)
        with self._lock:
            self._queues[user_id].add(inbox)
        return inbox

    def unsubscribe(self, user_id, inbox):
        with self._lock:
            self._queues[user_id].discard(inbox)
            if not self._queues[user_id]:
                del self._queues[user_id]

    def publish(self, user_id, event):
        with self._lock:
            inboxes = list(self._queues.get(user_id, ()))
        for inbox in inboxes:
            try:
                inbox.put_nowait(event)
            except queue.Full:
                pass


hub = LiveHub()


def unread_count(user_id):
    return db.session.scalar(db.select(db.func.count(Notification.id)).where(
        Notification.user_id == user_id, Notification.is_read.is_(False)))


def notify(user, kind, text, link="", email_subject=None, email_body=None):
    """Store a notification, push it to the user's open tabs and optionally email them. Caller commits."""
    item = Notification(user_id=user.id, kind=kind, text=text[:300], link=link[:300])
    db.session.add(item)
    db.session.flush()
    hub.publish(user.id, {"type": "notification", "text": item.text,
                          "url": url_for("notifications.open_item", item_id=item.id),
                          "unread": unread_count(user.id)})
    if email_subject:
        body = email_body or text
        if link:
            body += f"\n\nOpen: {site_url(link)}"
        send_email(user.email, email_subject, body)
    return item


@bp.app_context_processor
def notification_badge():
    count = 0
    if current_user.is_authenticated:
        count = unread_count(current_user.id)
    return {"unread_notifications": count}


@bp.get("/")
@login_required
def index():
    items = db.session.scalars(db.select(Notification).where(Notification.user_id == current_user.id)
                               .order_by(Notification.created_at.desc(), Notification.id.desc()).limit(100)).all()
    return render_template("notifications/index.html", items=items)


@bp.get("/<int:item_id>")
@login_required
def open_item(item_id):
    item = db.get_or_404(Notification, item_id)
    if item.user_id != current_user.id:
        abort(404)
    item.is_read = True
    db.session.commit()
    # Links are written by the app itself, but only ever follow on-site paths.
    target = item.link if item.link.startswith("/") and not item.link.startswith("//") else url_for("notifications.index")
    return redirect(target)


@bp.post("/read-all")
@login_required
def read_all():
    db.session.execute(db.update(Notification).where(
        Notification.user_id == current_user.id, Notification.is_read.is_(False)).values(is_read=True))
    db.session.commit()
    hub.publish(current_user.id, {"type": "notification-count", "unread": 0})
    return redirect(url_for("notifications.index"))


def same_origin():
    """Browsers always send Origin on WebSocket handshakes; refuse other sites (cross-site WebSocket hijacking)."""
    origin = request.headers.get("Origin")
    return bool(origin) and urlsplit(origin).netloc.lower() in allowed_hosts()


@sock.route("/ws")
def live(ws):
    if not current_user.is_authenticated or not same_origin():
        ws.close(reason=1008, message="Not allowed")
        return
    user_id = current_user.id
    inbox = hub.subscribe(user_id)
    db.session.remove()  # don't hold a database connection open for the life of the socket
    try:
        while ws.connected:
            try:
                event = inbox.get(timeout=PING_SECONDS)
            except queue.Empty:
                event = {"type": "ping"}
            ws.send(json.dumps(event))
    except Exception as error:  # the browser went away
        log.debug("WebSocket for user %s closed: %s", user_id, error)
    finally:
        hub.unsubscribe(user_id, inbox)
