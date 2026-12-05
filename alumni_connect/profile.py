from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from alumni_connect.career import career_path, profile_values
from alumni_connect.extensions import db
from alumni_connect.forms import ProfileForm
from alumni_connect.models import Department

bp = Blueprint("profile", __name__)
ALUMNI_ONLY_FIELDS = ("company", "job_title", "linkedin_url", "show_linkedin", "open_to_mentoring")
STUDENT_ONLY_FIELDS = ("cgpa", "internships", "projects", "certifications")
COUNT_FIELDS = ("internships", "projects", "certifications")


def build_profile_form(profile, role):
    form = ProfileForm(obj=profile)
    form.department_id.choices = [(0, "Not selected")] + [
        (department.id, department.name)
        for department in db.session.scalars(db.select(Department).order_by(Department.name))]
    if form.department_id.data is None:
        form.department_id.data = 0
    if role == "student":
        form.graduation_year.label.text = "Expected graduation year"
        for name in ALUMNI_ONLY_FIELDS:
            delattr(form, name)
    else:
        for name in STUDENT_ONLY_FIELDS:
            delattr(form, name)
    return form


def save_profile(form, profile):
    for field in form:
        if field.name not in ("csrf_token", "submit", "department_id"):
            value = field.data
            if field.name in COUNT_FIELDS and value is None:
                value = 0
            setattr(profile, field.name, value.strip() if isinstance(value, str) else value)
    profile.department_id = form.department_id.data or None


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def edit():
    if current_user.role == "admin" or current_user.profile is None:
        abort(404)
    profile = current_user.profile
    form = build_profile_form(profile, current_user.role)
    if form.validate_on_submit():
        save_profile(form, profile)
        db.session.commit()
        flash("Profile saved.")
        return redirect(url_for("profile.edit"))
    career = career_path(profile_values(profile), current_user.id) if current_user.role == "student" else None
    return render_template("profile.html", form=form, career=career)


@bp.post("/profile/career-preview")
@login_required
def career_preview():
    """Re-score the career card from the unsaved form values (called by static/js/career.js)."""
    if current_user.role != "student" or current_user.profile is None:
        abort(404)
    form = build_profile_form(current_user.profile, "student")
    if not form.validate_on_submit():
        return render_template("components/career_card.html", career={"state": "invalid"})
    department = db.session.get(Department, form.department_id.data) if form.department_id.data else None
    values = {"department": department.name if department else "", "skills": form.skills.data or "",
              "graduation_year": form.graduation_year.data, "cgpa": form.cgpa.data,
              **{name: form[name].data or 0 for name in COUNT_FIELDS}}
    return render_template("components/career_card.html", career=career_path(values, current_user.id))
