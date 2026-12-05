from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.orm import selectinload

from alumni_connect.access import admin_required, member_required, role_required
from alumni_connect.extensions import db
from alumni_connect.forms import AnswerForm, QuestionForm
from alumni_connect.models import TOPICS, Answer, AnswerVote, Question, User
from alumni_connect.notifications import notify

bp = Blueprint("forum", __name__, url_prefix="/forum")


def can_reply(question):
    """Alumni answer any question; a student may only follow up on their own question."""
    return current_user.role == "alumni" or (current_user.role == "student" and question.author_id == current_user.id)


@bp.get("/")
@member_required
def index():
    is_admin = current_user.role == "admin"
    # Alumni start on unanswered questions, which is where their help is needed.
    show = request.args.get("show", "unanswered" if current_user.role == "alumni" else "all")
    topic = request.args.get("topic", "")
    query = db.select(Question).options(selectinload(Question.answers), selectinload(Question.author))
    if not is_admin:
        query = query.where(Question.is_hidden.is_(False))
    if topic in TOPICS:
        query = query.where(Question.topic == topic)
    if show == "unanswered":
        query = query.where(~Question.answers.any(db.and_(
            Answer.is_hidden.is_(False), Answer.author.has(User.role == "alumni"))))
    page = db.paginate(query.order_by(Question.created_at.desc()), per_page=20, error_out=False)
    return render_template("forum/index.html", page=page, topics=TOPICS, topic=topic, show=show)


@bp.route("/ask", methods=["GET", "POST"])
@role_required("student")
def ask():
    form = QuestionForm()
    if form.validate_on_submit():
        question = Question(author_id=current_user.id, title=form.title.data.strip(),
                            topic=form.topic.data, body=form.body.data.strip())
        db.session.add(question)
        db.session.commit()
        flash("Your question has been posted.")
        return redirect(url_for("forum.question", question_id=question.id))
    return render_template("forum/ask.html", form=form)


@bp.get("/<int:question_id>")
@member_required
def question(question_id):
    item = db.get_or_404(Question, question_id)
    is_admin = current_user.role == "admin"
    if item.is_hidden and not is_admin:
        abort(404)
    form = AnswerForm() if can_reply(item) else None
    answers = item.visible_answers(include_hidden=is_admin)
    my_votes = set(db.session.scalars(db.select(AnswerVote.answer_id).where(
        AnswerVote.user_id == current_user.id, AnswerVote.answer_id.in_([answer.id for answer in answers]))))
    return render_template("forum/question.html", question=item, form=form, answers=answers, my_votes=my_votes,
                           accepted=next((answer for answer in answers if answer.is_accepted), None))


@bp.post("/<int:question_id>/answer")
@member_required
def answer(question_id):
    item = db.get_or_404(Question, question_id)
    if item.is_hidden:
        abort(404)
    if not can_reply(item):
        abort(403)
    form = AnswerForm()
    if form.validate_on_submit():
        db.session.add(Answer(question_id=item.id, author_id=current_user.id, body=form.body.data.strip()))
        link = url_for("forum.question", question_id=item.id)
        if item.author_id != current_user.id:
            notify(item.author, "answer", f"{current_user.name} replied to your question \"{item.title}\"", link,
                   email_subject="New reply to your question")
        else:
            # A student's follow-up: let the alumni who already replied know.
            for alumnus in {answer.author for answer in item.visible_answers() if answer.author.role == "alumni"}:
                notify(alumnus, "follow-up", f"{current_user.name} followed up on \"{item.title}\"", link,
                       email_subject="A student followed up on a question you answered")
        db.session.commit()
        flash("Your reply has been posted.")
        return redirect(url_for("forum.question", question_id=item.id))
    return render_template("forum/question.html", question=item, form=form,
                           answers=item.visible_answers()), 422


@bp.post("/<int:question_id>/toggle-hidden")
@admin_required
def toggle_question(question_id):
    item = db.get_or_404(Question, question_id)
    item.is_hidden = not item.is_hidden
    db.session.commit()
    flash("Question hidden." if item.is_hidden else "Question visible again.")
    return redirect(url_for("forum.question", question_id=item.id))


@bp.post("/answers/<int:answer_id>/toggle-hidden")
@admin_required
def toggle_answer(answer_id):
    item = db.get_or_404(Answer, answer_id)
    item.is_hidden = not item.is_hidden
    db.session.commit()
    flash("Reply hidden." if item.is_hidden else "Reply visible again.")
    return redirect(url_for("forum.question", question_id=item.question_id))


def visible_answer_or_404(answer_id):
    item = db.get_or_404(Answer, answer_id)
    if item.is_hidden or item.question.is_hidden:
        abort(404)
    return item


@bp.post("/answers/<int:answer_id>/vote")
@member_required
def vote(answer_id):
    item = visible_answer_or_404(answer_id)
    if current_user.role == "admin" or item.author_id == current_user.id:
        abort(403)
    existing = db.session.scalar(db.select(AnswerVote).filter_by(answer_id=item.id, user_id=current_user.id))
    if existing:
        db.session.delete(existing)
    else:
        db.session.add(AnswerVote(answer_id=item.id, user_id=current_user.id))
    db.session.commit()
    return redirect(url_for("forum.question", question_id=item.question_id, _anchor=f"answer-{item.id}"))


@bp.post("/answers/<int:answer_id>/accept")
@role_required("student")
def accept(answer_id):
    item = visible_answer_or_404(answer_id)
    if item.question.author_id != current_user.id or item.author.role != "alumni":
        abort(403)
    accepting = not item.is_accepted
    for answer in item.question.answers:
        answer.is_accepted = False
    item.is_accepted = accepting
    if accepting:
        notify(item.author, "accepted-answer", f"{current_user.name} marked your reply as the answer that helped "
               f"on \"{item.question.title}\"", url_for("forum.question", question_id=item.question_id),
               email_subject="Your forum answer helped a student")
    db.session.commit()
    flash("Marked as the answer that helped. Thanks!" if accepting else "Answer unmarked.")
    return redirect(url_for("forum.question", question_id=item.question_id, _anchor=f"answer-{item.id}"))
