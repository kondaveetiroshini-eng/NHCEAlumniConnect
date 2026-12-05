import os
import subprocess  # nosec B404 - only fixed ML job commands are started
import sys
from datetime import datetime, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from alumni_connect.access import admin_required
from alumni_connect.career import call_service
from alumni_connect.extensions import db
from alumni_connect.forms import DepartmentForm
from alumni_connect.matching import announce_matches
from alumni_connect.models import Answer, Connection, Department, PredictionLog, Question, User, utcnow
from alumni_connect.notifications import notify
from alumni_connect.profile import build_profile_form, save_profile
from ml import status

bp = Blueprint("admin", __name__, url_prefix="/admin")

# The only commands the ML health page can start (no user input reaches them).
ML_JOBS = {
    "drift": ("Drift check", ["-m", "ml.drift"]),
    "retrain": ("Retraining", ["-m", "ml.retrain", "--reason", "manual (admin)"]),
}


def member_or_404(user_id):
    user = db.get_or_404(User, user_id)
    if user.role == "admin":
        abort(404)
    return user


@bp.get("/")
@admin_required
def dashboard():
    pending = db.session.scalars(db.select(User).where(
        User.role != "admin", User.is_approved.is_(False)).order_by(User.created_at)).all()
    counts = {
        "Approved alumni": db.session.scalar(db.select(db.func.count(User.id)).where(
            User.role == "alumni", User.is_approved.is_(True))),
        "Approved students": db.session.scalar(db.select(db.func.count(User.id)).where(
            User.role == "student", User.is_approved.is_(True))),
        "Questions": db.session.scalar(db.select(db.func.count(Question.id))),
        "Answers": db.session.scalar(db.select(db.func.count(Answer.id))),
    }
    return render_template("admin/dashboard.html", pending=pending, counts=counts)


@bp.post("/members/<int:user_id>/approve")
@admin_required
def approve(user_id):
    user = member_or_404(user_id)
    user.is_approved = True
    notify(user, "approved", "Your account is approved. The forum and Find alumni are open to you now.",
           url_for("forum.index"), email_subject="Your NHCE Alumni Connect account is approved")
    db.session.flush()
    announce_matches(user)
    db.session.commit()
    flash(f"Approved {user.name}.")
    return redirect(request.referrer or url_for("admin.dashboard"))


@bp.post("/members/<int:user_id>/reject")
@admin_required
def reject(user_id):
    user = member_or_404(user_id)
    if user.is_approved:
        abort(400)
    # Pending accounts cannot post yet, so removing them leaves nothing behind.
    db.session.delete(user)
    db.session.commit()
    flash("Registration rejected and removed.")
    return redirect(url_for("admin.dashboard"))


@bp.get("/members")
@admin_required
def members():
    role = request.args.get("role", "alumni")
    if role not in ("alumni", "student"):
        role = "alumni"
    query = db.select(User).where(User.role == role).order_by(User.created_at.desc())
    page = db.paginate(query, per_page=25, error_out=False)
    return render_template("admin/members.html", page=page, role=role)


@bp.post("/members/<int:user_id>/toggle-active")
@admin_required
def toggle_active(user_id):
    user = member_or_404(user_id)
    user.is_active = not user.is_active
    db.session.commit()
    flash(f"{user.name} is now {'active' if user.is_active else 'deactivated'}.")
    return redirect(url_for("admin.members", role=user.role))


@bp.route("/members/<int:user_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_member(user_id):
    user = member_or_404(user_id)
    form = build_profile_form(user.profile, user.role)
    if form.validate_on_submit():
        save_profile(form, user.profile)
        db.session.commit()
        flash(f"Saved {user.name}'s record.")
        return redirect(url_for("admin.members", role=user.role))
    return render_template("admin/edit.html", form=form, member=user)


@bp.route("/departments", methods=["GET", "POST"])
@admin_required
def departments():
    form = DepartmentForm()
    if form.validate_on_submit():
        name = form.name.data.strip()
        if db.session.scalar(db.select(Department).filter_by(name=name)):
            form.name.errors.append("This department already exists.")
        else:
            db.session.add(Department(name=name))
            db.session.commit()
            flash(f"Added {name}.")
            return redirect(url_for("admin.departments"))
    items = db.session.scalars(db.select(Department).order_by(Department.name)).all()
    return render_template("admin/departments.html", form=form, departments=items)


def last_log_lines(count=15):
    logs = [status.reports_dir() / f"{name}.log" for name in ML_JOBS]
    logs = [path for path in logs if path.exists()]
    if not logs:
        return None, []
    latest = max(logs, key=lambda path: path.stat().st_mtime)
    lines = latest.read_text(encoding="utf-8", errors="replace").splitlines()
    return latest.stem, [line for line in lines if "INFO" not in line and "WARNING" not in line][-count:]


@bp.get("/ml")
@admin_required
def ml_health():
    week_ago = utcnow() - timedelta(days=7)
    predictions = {name: {"total": total, "week": db.session.scalar(
        db.select(db.func.count(PredictionLog.id)).where(PredictionLog.model_name == name,
                                                         PredictionLog.created_at >= week_ago))}
        for name, total in db.session.execute(db.select(PredictionLog.model_name, db.func.count(PredictionLog.id))
                                              .group_by(PredictionLog.model_name)).all()}
    history = status.read_json(status.HISTORY_FILE, [])
    answered = db.select(db.func.count(Connection.id)).where(Connection.status.in_(("accepted", "declined")))
    feedback = {"answered": db.session.scalar(answered), "since_retrain": None}
    if history and history[-1].get("time_utc"):
        since = datetime.fromisoformat(history[-1]["time_utc"])
        feedback["since_retrain"] = db.session.scalar(answered.where(Connection.responded_at >= since))
    job_name, log_lines = last_log_lines()
    service = call_service("/health")
    return render_template("admin/ml.html", service=service, predictions=predictions, feedback=feedback,
                           drift=status.read_json(status.DRIFT_FILE, {}), history=list(reversed(history[-8:])),
                           job=status.running_job(), jobs=ML_JOBS, job_name=job_name, log_lines=log_lines)


@bp.post("/ml/run/<job>")
@admin_required
def ml_run(job):
    if job not in ML_JOBS:
        abort(404)
    label, arguments = ML_JOBS[job]
    if status.running_job():
        flash("Another ML job is still running. Please wait for it to finish.")
        return redirect(url_for("admin.ml_health"))
    status.claim_lock(label)
    log_path = status.reports_dir() / f"{job}.log"
    try:
        with log_path.open("w", encoding="utf-8") as log:
            subprocess.Popen(  # nosec B603 - fixed command, no shell
                [sys.executable, *arguments], cwd=status.PROJECT_DIR, stdout=log, stderr=subprocess.STDOUT,
                env=os.environ | {"MLFLOW_DISABLE_AGENT_HINT": "1", "PYTHONIOENCODING": "utf-8"},
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        status.release_lock()
        flash(f"Could not start {label.lower()}.")
        return redirect(url_for("admin.ml_health"))
    flash(f"{label} started. Refresh this page in a minute to see the result.")
    return redirect(url_for("admin.ml_health"))
