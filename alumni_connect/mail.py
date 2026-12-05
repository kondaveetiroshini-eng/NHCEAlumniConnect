"""Outgoing email. Sent by SMTP when MAIL_SERVER is set, otherwise saved to the outbox folder.

Sending never breaks a page: failures are logged and the user's action still succeeds.
"""

import logging
import re
import smtplib
import ssl
import threading
from email.message import EmailMessage
from pathlib import Path

from flask import current_app

from alumni_connect.models import utcnow

log = logging.getLogger(__name__)


def public_link():
    """The tunnel link saved by start_all.ps1, if any."""
    path = current_app.config.get("PUBLIC_LINK_FILE")
    try:
        link = Path(path).read_text(encoding="utf-8-sig").strip() if path else ""
    except OSError:
        return ""
    return link if re.fullmatch(r"https://[a-z0-9-]+\.trycloudflare\.com", link) else ""


def site_url(path):
    """Absolute link for emails. Never built from the request's Host header, which a client can forge."""
    base = current_app.config.get("SITE_URL") or public_link() or "http://127.0.0.1:5000"
    return base.rstrip("/") + path


def build_message(to, subject, body, attachments=(), html_body=None):
    message = EmailMessage()
    message["From"] = (current_app.config.get("MAIL_FROM")
                       or "NHCE Alumni Connect <nhcealumniconnect@gmail.com>")
    message["To"] = to
    message["Subject"] = subject
    message.set_content(f"{body}\n\n--\nNHCE Alumni Connect (independent academic prototype)\n")
    if html_body:
        message.add_alternative(html_body, subtype="html")
    for filename, content, maintype, subtype in attachments:
        message.add_attachment(content, maintype=maintype, subtype=subtype, filename=filename)
    return message


def mail_settings():
    config = current_app.config
    return {"server": config["MAIL_SERVER"], "port": config.get("MAIL_PORT", 587),
            "username": config.get("MAIL_USERNAME", ""), "password": config.get("MAIL_PASSWORD", "")}


def deliver(settings, message):
    """Send over SMTP with STARTTLS; raises on failure."""
    with smtplib.SMTP(settings["server"], settings["port"], timeout=20) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        if settings["username"]:
            smtp.login(settings["username"], settings["password"])
        smtp.send_message(message)


def smtp_send(settings, message):
    try:
        deliver(settings, message)
    except (OSError, smtplib.SMTPException) as error:
        log.warning("Email to %s failed: %s", message["To"], error)


def send_email(to, subject, body, attachments=(), html_body=None, synchronous=False):
    message = build_message(to, subject, body, attachments, html_body)
    config = current_app.config
    if config.get("MAIL_SERVER"):
        if synchronous:
            deliver(mail_settings(), message)
            return
        # SMTP can be slow; send in the background so the page responds at once.
        threading.Thread(target=smtp_send, args=(mail_settings(), message), daemon=True).start()
        return
    outbox = config.get("MAIL_OUTBOX")
    if not outbox:
        current_app.extensions.setdefault("sent_mail", []).append(message)
        return
    try:
        folder = Path(outbox)
        folder.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^a-z0-9]+", "-", subject.lower()).strip("-")[:40]
        (folder / f"{utcnow():%Y%m%d-%H%M%S-%f}-{slug}.eml").write_bytes(bytes(message))
    except OSError as error:
        log.warning("Could not save email to outbox: %s", error)
