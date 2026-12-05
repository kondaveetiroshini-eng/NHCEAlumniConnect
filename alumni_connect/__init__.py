import click
import re
from datetime import timezone
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from flask import Flask, current_app, render_template, request
from flask_wtf.csrf import CSRFError

from alumni_connect.config import ConfigurationError, load_config
from alumni_connect.extensions import csrf, db, login_manager, migrate, sock

INDIA = ZoneInfo("Asia/Kolkata")


def create_app(test_config=None):
    app = Flask(__name__)
    try:
        app.config.from_mapping(load_config(test_config))
    except ConfigurationError as error:
        raise click.ClickException(str(error)) from None

    db.init_app(app)
    if app.config.get("BEHIND_PROXY"):
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    if app.config.get("PUBLIC_HOSTS"):
        # Netlify forwards with our tunnel host, so Flask-WTF's own referrer check would reject every form.
        app.config["WTF_CSRF_SSL_STRICT"] = False

        @app.before_request
        def referrer_from_known_host():
            if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.is_secure:
                referrer = urlsplit(request.referrer or "")
                if referrer.scheme != "https" or referrer.netloc.lower() not in allowed_hosts():
                    raise CSRFError("The referrer does not match this site.")
    migrate.init_app(app, db)
    csrf.init_app(app)
    login_manager.init_app(app)
    sock.init_app(app)

    from alumni_connect import (admin, assistant, auth, connections, directory, events, feed, forum,  # noqa: F401
                                jobs, models, notifications, photos, profile, sessions)
    from alumni_connect.cli import register_commands
    from alumni_connect.main import main

    for blueprint in (main, auth.bp, forum.bp, directory.bp, connections.bp, profile.bp, admin.bp, assistant.bp,
                      notifications.bp, jobs.bp, events.bp, feed.bp, photos.bp, sessions.bp):
        app.register_blueprint(blueprint)
    register_commands(app)

    @app.template_filter("local")
    def local_time(value, fmt="%d %b %Y"):
        """Times are stored in UTC; show them in India Standard Time."""
        return value.replace(tzinfo=timezone.utc).astimezone(INDIA).strftime(fmt) if value else ""

    def error_page(status, message):
        return render_template("errors/status.html", status=status, message=message), status

    app.register_error_handler(403, lambda error: error_page(403, "You do not have access to this page."))
    app.register_error_handler(404, lambda error: (render_template("errors/404.html"), 404))
    app.register_error_handler(CSRFError, lambda error: error_page(400, "The form expired. Go back, reload and try again."))
    app.register_error_handler(500, lambda error: error_page(500, "Something went wrong. Please try again."))

    @app.after_request
    def security_headers(response):
        # Live updates use a WebSocket to this same host; only a plain host[:port] is ever echoed back.
        host = request.host if re.fullmatch(r"[A-Za-z0-9.\-]+(:\d+)?", request.host or "") else ""
        connect = f"connect-src 'self' ws://{host} wss://{host}; " if host else ""
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self'; img-src 'self'; " + connect
            + "frame-ancestors 'none'; form-action 'self'")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        if not request.path.startswith("/static/"):
            # Pages are personal; a forwarding CDN must never hand one visitor's page to another.
            response.headers.setdefault("Cache-Control", "private, no-store")
        return response

    return app


def allowed_hosts():
    """This request's own host plus any configured public names that forward here."""
    return {request.host.lower(), *current_app.config.get("PUBLIC_HOSTS", ())}
