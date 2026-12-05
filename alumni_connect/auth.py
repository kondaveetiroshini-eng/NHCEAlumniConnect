import hashlib
import hmac
import secrets
import smtplib
from datetime import timedelta

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from alumni_connect.extensions import db, login_manager
from alumni_connect.forms import (EmailForm, ForgotPasswordForm, LoginForm, RegisterForm,
                                  ResetPasswordCodeForm, ResetPasswordForm)
from alumni_connect.mail import send_email, site_url
from alumni_connect.models import PasswordResetCode, Profile, User, utcnow

bp = Blueprint("auth", __name__)
LOGIN_ROLES = ("alumni", "student", "admin")
SIGNUP_ROLES = ("alumni", "student")
VERIFY_MAX_AGE = 3 * 24 * 3600
RESET_MAX_AGE = 3600
RESET_CODE_MAX_AGE = 10 * 60
RESET_CODE_RESEND_DELAY = 60
RESET_CODE_MAX_ATTEMPTS = 5
LINK_SENT = "If an account exists for that email, we've sent a link. Check your inbox (and spam folder)."
RESET_CODE_SENT = ("If an account exists for that email, we've sent a verification code. "
                   "Check your inbox.")


def serializer(purpose):
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=purpose)


def make_token(user, purpose):
    # The password-hash tail makes a reset link stop working once the password changes.
    return serializer(purpose).dumps({"id": user.id, "h": user.password_hash[-16:]})


def user_from_token(token, purpose, max_age):
    try:
        data = serializer(purpose).loads(token, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None
    user = db.session.get(User, data.get("id")) if isinstance(data, dict) else None
    if user is None or not user.is_active or user.password_hash[-16:] != data.get("h"):
        return None
    return user


def reset_code_hash(user_id, code):
    key = current_app.config["SECRET_KEY"].encode()
    value = f"{user_id}:{code}".encode()
    return hmac.new(key, value, hashlib.sha256).hexdigest()


def verification_required():
    return current_app.config.get("REQUIRE_EMAIL_VERIFICATION", True)


def send_verification(user):
    link = site_url(url_for("auth.verify_email", token=make_token(user, "verify-email")))
    send_email(user.email, "Confirm your email for NHCE Alumni Connect",
               f"Hi {user.name},\n\nPlease confirm your email address by opening this link "
               f"(valid for 3 days):\n{link}\n\nIf you didn't sign up, you can ignore this email.")


@login_manager.user_loader
def load_user(user_id):
    user = db.session.get(User, int(user_id))
    return user if user and user.is_active else None


@login_manager.unauthorized_handler
def unauthorized():
    flash("Please sign in to continue.")
    return redirect(url_for("auth.login", role="student", next=request.path))


def home_url(user):
    return url_for("admin.dashboard") if user.role == "admin" else url_for("feed.index")


def safe_next(target):
    """Only follow redirects to pages on this site."""
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return None


@bp.route("/<role>/login", methods=["GET", "POST"])
def login(role):
    if role not in LOGIN_ROLES:
        abort(404)
    if current_user.is_authenticated:
        return redirect(home_url(current_user))
    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.scalar(db.select(User).filter_by(email=form.email.data))
        if user and user.role == role and user.is_active and user.check_password(form.password.data):
            if not user.email_verified and verification_required():
                form.form_errors.append("Please confirm your email first: open the link we emailed you. "
                                        "Need a new one? Use \"Resend confirmation email\" below.")
            else:
                login_user(user)
                return redirect(safe_next(request.args.get("next")) or home_url(user))
        else:
            form.form_errors.append("Email or password is incorrect.")
    return render_template("auth/form.html", form=form, role=role, mode="login",
                           title=f"{role.title()} sign in")


@bp.route("/<role>/register", methods=["GET", "POST"])
def register(role):
    if role not in SIGNUP_ROLES:
        abort(404)
    if current_user.is_authenticated:
        return redirect(home_url(current_user))
    form = RegisterForm()
    if form.validate_on_submit():
        if db.session.scalar(db.select(User).filter_by(email=form.email.data)):
            form.email.errors.append("An account with this email already exists.")
        else:
            verify = verification_required()
            approve = bool(current_app.config.get("AUTO_APPROVE_SIGNUPS"))
            user = User(email=form.email.data, role=role, email_verified=not verify, is_approved=approve)
            user.set_password(form.password.data)
            user.profile = Profile(full_name=form.full_name.data.strip())
            db.session.add(user)
            db.session.commit()
            if verify:
                send_verification(user)
                flash("Account created. We've emailed you a link to confirm your address. After that, sign in "
                      "to complete your profile; an admin will approve your account.")
                return redirect(url_for("auth.login", role=role))
            login_user(user)
            if approve:
                flash("Welcome! Your account is ready. Add your skills on My profile to get matches.")
                return redirect(url_for("profile.edit"))
            flash("Account created and signed in. Complete your profile; an admin will approve your account.")
            return redirect(url_for("profile.edit"))
    return render_template("auth/form.html", form=form, role=role, mode="register",
                           title=f"Create {role} account")


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("main.landing"))


@bp.get("/verify-email/<token>")
def verify_email(token):
    user = user_from_token(token, "verify-email", VERIFY_MAX_AGE)
    if user is None:
        flash("That confirmation link is invalid or has expired. Request a new one below.")
        return redirect(url_for("auth.resend_verification"))
    user.email_verified = True
    db.session.commit()
    flash("Email confirmed. You can sign in now.")
    return redirect(url_for("auth.login", role=user.role))


@bp.route("/resend-verification", methods=["GET", "POST"])
def resend_verification():
    form = EmailForm()
    if form.validate_on_submit():
        user = db.session.scalar(db.select(User).filter_by(email=form.email.data))
        if user and user.is_active and not user.email_verified:
            send_verification(user)
        flash(LINK_SENT)
        return redirect(url_for("auth.resend_verification"))
    return render_template("auth/simple.html", form=form, title="Resend confirmation email",
                           description="Enter the email you signed up with and we'll send a new confirmation link.")


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    form = ForgotPasswordForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = db.session.scalar(db.select(User).filter_by(email=email))
        if user and user.is_active:
            now = utcnow()
            reset = db.session.scalar(db.select(PasswordResetCode).filter_by(user_id=user.id).with_for_update())
            can_send = reset is None or reset.created_at <= now - timedelta(seconds=RESET_CODE_RESEND_DELAY)
            if can_send:
                code = f"{secrets.randbelow(1_000_000):06d}"
                if reset is None:
                    reset = PasswordResetCode(user_id=user.id)
                    db.session.add(reset)
                reset.code_hash = reset_code_hash(user.id, code)
                reset.created_at = now
                reset.expires_at = now + timedelta(seconds=RESET_CODE_MAX_AGE)
                reset.attempts = 0
                db.session.commit()
                subject = "Verify your identity"
                body = f"""Verify your identity

Code requested

Your NHCE Alumni Connect password reset code is: {code}

This code expires in 10 minutes.
If you did not request this reset, you can ignore this email.

NHCE Alumni Connect
"""
                code_cells = "".join(
                    f'<td style="background:#fff;border-radius:4px;padding:8px 12px;'
                    f'font:700 24px monospace;color:#202124;text-align:center">{digit}</td>'
                    for digit in code
                )
                html_body = f"""<!doctype html>
<html lang="en">
  <body style="margin:0;background:#f3f6fa;font-family:Arial,sans-serif;color:#202124">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0"
           style="background:#f3f6fa;padding:32px 12px">
      <tr>
        <td align="center">
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0"
                 style="max-width:560px;background:#fff;border-radius:8px">
            <tr>
              <td style="padding:32px">
                <h1 style="margin:0 0 24px;font-size:24px">Verify your identity</h1>
                <p style="margin:0 0 16px;color:#5f6368">Code requested</p>
                <p style="margin:0 0 16px">Use this code to reset your NHCE Alumni Connect password:</p>
                <table role="presentation" cellspacing="6" cellpadding="0" style="margin:0 0 20px">
                  <tr>{code_cells}</tr>
                </table>
                <p style="margin:0 0 16px">This code expires in 10 minutes.</p>
                <p style="margin:0 0 24px;color:#5f6368">
                  If you did not request this reset, you can ignore this email.
                </p>
                <p style="margin:0;color:#5f6368">NHCE Alumni Connect</p>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>"""
                try:
                    send_email(user.email, subject, body, html_body=html_body, synchronous=True)
                except (OSError, smtplib.SMTPException) as error:
                    db.session.delete(reset)
                    db.session.commit()
                    current_app.logger.warning("Password-reset email delivery failed for user id %s: %s",
                                               user.id, error)
        flash(RESET_CODE_SENT)
        return redirect(url_for("auth.reset_password_code"))
    return render_template("auth/simple.html", form=form, title="Forgot your password?",
                           description="Enter your registered email address to receive a verification code.")


@bp.route("/reset-password", methods=["GET", "POST"])
def reset_password_code():
    form = ResetPasswordCodeForm()
    if form.validate_on_submit():
        user = db.session.scalar(db.select(User).filter_by(email=form.email.data))
        reset = (db.session.scalar(db.select(PasswordResetCode).filter_by(user_id=user.id).with_for_update())
                 if user and user.is_active else None)
        now = utcnow()
        if reset and reset.expires_at > now and reset.attempts < RESET_CODE_MAX_ATTEMPTS:
            if hmac.compare_digest(reset.code_hash, reset_code_hash(user.id, form.code.data)):
                user.set_password(form.password.data)
                user.email_verified = True
                db.session.delete(reset)
                db.session.commit()
                flash("Password changed. Sign in with your new password.")
                return redirect(url_for("auth.login", role=user.role))
            reset.attempts += 1
            db.session.commit()
        elif reset and reset.expires_at <= now:
            db.session.delete(reset)
            db.session.commit()
        form.code.errors.append("That code is invalid or expired. Request a new one if needed.")
        form.code.data = ""
    return render_template("auth/simple.html", form=form, title="Verify your code",
                           description="Enter the code sent to your email and choose a new password.")


@bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    user = user_from_token(token, "reset-password", RESET_MAX_AGE)
    if user is None:
        flash("That reset link is invalid, already used or expired. Request a new one.")
        return redirect(url_for("auth.forgot_password"))
    form = ResetPasswordForm()
    if form.validate_on_submit():
        user.set_password(form.password.data)
        user.email_verified = True  # the link proves they own the email
        db.session.commit()
        flash("Password changed. Sign in with your new password.")
        return redirect(url_for("auth.login", role=user.role))
    return render_template("auth/simple.html", form=form, title="Choose a new password",
                           description=f"Setting a new password for {user.email}.")
