from functools import wraps

from flask import abort, flash, redirect, url_for
from flask_login import current_user, login_required


def member_required(view):
    """Signed-in alumni or student whose account an admin has approved."""
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.role == "admin":
            return view(*args, **kwargs)
        if not current_user.is_approved:
            flash("Your account is waiting for admin approval. You can complete your profile meanwhile.")
            return redirect(url_for("profile.edit"))
        return view(*args, **kwargs)
    return wrapped


def role_required(role):
    def decorate(view):
        @wraps(view)
        @member_required
        def wrapped(*args, **kwargs):
            if current_user.role != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorate


admin_required = role_required("admin")
