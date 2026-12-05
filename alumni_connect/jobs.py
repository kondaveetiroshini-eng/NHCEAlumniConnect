from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import or_

from alumni_connect.access import admin_required, member_required
from alumni_connect.extensions import db
from alumni_connect.forms import JobForm
from alumni_connect.matching import job_fit
from alumni_connect.models import JOB_KINDS, Job, Profile, User
from alumni_connect.notifications import notify

bp = Blueprint("jobs", __name__, url_prefix="/jobs")
NOTIFY_LIMIT = 50


def can_post():
    return current_user.role in ("alumni", "admin")


def can_manage(job):
    return current_user.role == "admin" or job.poster_id == current_user.id


def visible_job_or_404(job_id):
    job = db.get_or_404(Job, job_id)
    if job.is_hidden and current_user.role != "admin":
        abort(404)
    return job


def notify_matching_students(job):
    """Tell students whose skills cover at least half of what the job asks for (in-app only)."""
    students = db.session.scalars(db.select(Profile).join(User).where(
        User.role == "student", User.is_approved.is_(True), User.is_active.is_(True), Profile.skills != "")).all()
    ranked = sorted(((job_fit(student, job), student) for student in students), key=lambda item: -item[0][0])
    sent = 0
    for (score, matched), student in ranked:
        if score < 0.5 or not matched or sent >= NOTIFY_LIMIT:
            break
        notify(student.user, "job", f"New {job.kind.lower()} that fits your skills: {job.title} at {job.company} "
               f"({', '.join(matched[:3])})", url_for("jobs.detail", job_id=job.id))
        sent += 1
    return sent


@bp.get("/")
@member_required
def index():
    query = db.select(Job)
    if current_user.role != "admin":
        query = query.where(Job.is_hidden.is_(False))
    search = request.args.get("q", "").strip()[:100]
    kind = request.args.get("kind", "")
    show_closed = request.args.get("closed") == "1"
    if search:
        pattern = f"%{search}%"
        query = query.where(or_(Job.title.ilike(pattern), Job.company.ilike(pattern), Job.skills.ilike(pattern),
                                Job.location.ilike(pattern)))
    if kind in JOB_KINDS:
        query = query.where(Job.kind == kind)
    if not show_closed:
        query = query.where(Job.is_open.is_(True), or_(Job.deadline.is_(None), Job.deadline >= date.today()))
    page = db.paginate(query.order_by(Job.created_at.desc()), per_page=20, error_out=False)
    fits = {}
    if current_user.role == "student" and current_user.profile:
        fits = {job.id: job_fit(current_user.profile, job) for job in page.items}
    return render_template("jobs/index.html", page=page, search=search, kind=kind, kinds=JOB_KINDS,
                           show_closed=show_closed, fits=fits, can_post=can_post())


@bp.get("/<int:job_id>")
@member_required
def detail(job_id):
    job = visible_job_or_404(job_id)
    fit = job_fit(current_user.profile, job) if current_user.role == "student" and current_user.profile else None
    return render_template("jobs/detail.html", job=job, fit=fit, can_manage=can_manage(job))


@bp.route("/new", methods=["GET", "POST"])
@member_required
def create():
    if not can_post():
        abort(403)
    form = JobForm()
    if form.validate_on_submit():
        job = Job(poster_id=current_user.id)
        form.populate_obj(job)
        db.session.add(job)
        db.session.flush()
        notified = notify_matching_students(job)
        db.session.commit()
        flash(f"Job posted. {notified} student{'s' if notified != 1 else ''} with matching skills were notified.")
        return redirect(url_for("jobs.detail", job_id=job.id))
    return render_template("jobs/form.html", form=form, title="Post a job or internship")


@bp.route("/<int:job_id>/edit", methods=["GET", "POST"])
@member_required
def edit(job_id):
    job = visible_job_or_404(job_id)
    if not can_manage(job):
        abort(403)
    form = JobForm(obj=job)
    if form.validate_on_submit():
        form.populate_obj(job)
        db.session.commit()
        flash("Job updated.")
        return redirect(url_for("jobs.detail", job_id=job.id))
    return render_template("jobs/form.html", form=form, title="Edit job")


@bp.post("/<int:job_id>/toggle-open")
@member_required
def toggle_open(job_id):
    job = visible_job_or_404(job_id)
    if not can_manage(job):
        abort(403)
    job.is_open = not job.is_open
    db.session.commit()
    flash("Job reopened." if job.is_open else "Job closed for applications.")
    return redirect(url_for("jobs.detail", job_id=job.id))


@bp.post("/<int:job_id>/toggle-hidden")
@admin_required
def toggle_hidden(job_id):
    job = db.get_or_404(Job, job_id)
    job.is_hidden = not job.is_hidden
    db.session.commit()
    flash("Job hidden." if job.is_hidden else "Job visible again.")
    return redirect(url_for("jobs.detail", job_id=job.id))
