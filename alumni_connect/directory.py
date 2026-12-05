from flask import Blueprint, abort, render_template, request
from flask_login import current_user
from sqlalchemy import or_

from alumni_connect.access import member_required
from alumni_connect.career import match_for, match_scores, mentor_suggestions
from alumni_connect.extensions import db
from alumni_connect.forms import ConnectForm
from alumni_connect.models import Answer, Connection, Department, Profile, User

bp = Blueprint("directory", __name__, url_prefix="/alumni-directory")


def listed_alumni():
    """Only approved, active alumni appear; student profiles are never listed."""
    return (db.select(Profile).join(User)
            .where(User.role == "alumni", User.is_approved.is_(True), User.is_active.is_(True)))


@bp.get("/")
@member_required
def index():
    query = listed_alumni()
    search = request.args.get("q", "").strip()[:100]
    department = request.args.get("department", type=int)
    year = request.args.get("year", type=int)
    mentoring = request.args.get("mentoring") == "1"
    if search:
        pattern = f"%{search}%"
        query = query.where(or_(Profile.full_name.ilike(pattern), Profile.company.ilike(pattern),
                                Profile.job_title.ilike(pattern), Profile.skills.ilike(pattern)))
    if department:
        query = query.where(Profile.department_id == department)
    if year:
        query = query.where(Profile.graduation_year == year)
    if mentoring:
        query = query.where(Profile.open_to_mentoring.is_(True))
    page = db.paginate(query.order_by(Profile.full_name), per_page=20, error_out=False)
    departments = db.session.scalars(db.select(Department).order_by(Department.name)).all()
    suggestions = None
    matches = {}
    if current_user.role == "student":
        matches = match_scores(current_user.profile, current_user.id, page.items)
    if current_user.role == "student" and page.page == 1 and not (search or department or year or mentoring):
        alumni = db.session.scalars(listed_alumni().limit(500)).all()
        suggestions = mentor_suggestions(current_user.profile, current_user.id, alumni,
                                         request.args.get("role", "")[:60] or None)
    return render_template("directory/index.html", page=page, departments=departments, search=search,
                           department=department, year=year, mentoring=mentoring, suggestions=suggestions,
                           matches=matches)


@bp.get("/<int:user_id>")
@member_required
def detail(user_id):
    profile = db.session.scalar(listed_alumni().where(User.id == user_id))
    if profile is None:
        abort(404)
    answer_count = db.session.scalar(db.select(db.func.count(Answer.id)).where(
        Answer.author_id == user_id, Answer.is_hidden.is_(False)))
    connection = None
    match = None
    slots = []
    if current_user.role == "student":
        from alumni_connect.sessions import open_slots_for
        slots = open_slots_for(user_id)
        connection = db.session.scalar(db.select(Connection).filter_by(
            student_id=current_user.id, alumni_id=user_id))
        match = match_for(current_user.profile, current_user.id, profile)
    return render_template("directory/detail.html", profile=profile, answer_count=answer_count,
                           connection=connection, connect_form=ConnectForm(), match=match, slots=slots)
