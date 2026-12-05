"""Profile similarity: how alike a student and an alumnus are, and which forum questions suit an alumnus.

A transparent score (0-100%) built from shared skills, same department, overlapping words in
job title / bio / question text, and mentoring availability. It complements the ML mentor-match
model (which predicts whether an alumnus will accept a request) and needs no external service.
"""

import math
import re
from collections import Counter

from alumni_connect.extensions import db
from alumni_connect.models import Answer, Question, User
from ml.catalog import SKILL_ALIASES

WEIGHTS = {"skills": 0.55, "text": 0.25, "department": 0.15, "mentoring": 0.05}
STOPWORDS = set("""a an and are as at be but by for from has have i in is it its me my of on or our so that the
their them they this to was we with you your how what when where which who why can do does should would will
about into than then there these those also just like more most not only very any some all get got
""".split())


def skill_list(text):
    skills = []
    for part in str(text or "").replace(";", ",").split(","):
        skill = " ".join(part.strip().lower().split())
        skill = SKILL_ALIASES.get(skill, skill)
        if skill and skill not in skills:
            skills.append(skill)
    return skills


def skills_of(profile):
    return skill_list(profile.skills)


def job_fit(profile, job):
    """(0-1 score, matched skills) for a student and a job, from the job's wanted skills."""
    wanted, have = skill_list(job.skills), skills_of(profile)
    matched = [skill for skill in wanted if skill in have]
    if not wanted:
        return 0.0, []
    return round(len(matched) / len(wanted), 3), matched


def words(*texts):
    found = re.findall(r"[a-z][a-z0-9+#.]{1,}", " ".join(str(text or "") for text in texts).lower())
    return Counter(word.strip(".") for word in found if word.strip(".") not in STOPWORDS)


def cosine(left, right):
    shared = set(left) & set(right)
    if not shared:
        return 0.0
    dot = sum(left[word] * right[word] for word in shared)
    return dot / (math.sqrt(sum(v * v for v in left.values())) * math.sqrt(sum(v * v for v in right.values())))


def profile_text(profile):
    return words(profile.job_title, profile.bio, " ".join(skills_of(profile)))


def similarity(student, alumnus):
    """{"score": 0-1, "shared_skills": [...], "reasons": [...]} for one student/alumnus pair."""
    mine, theirs = skills_of(student), skills_of(alumnus)
    shared = [skill for skill in mine if skill in theirs]
    skill_score = len(shared) / len(set(mine) | set(theirs)) if mine and theirs else 0.0
    # Overlap is judged against the student's own list too, so a few strong matches still count.
    skill_score = max(skill_score, len(shared) / len(mine) * 0.8) if mine else 0.0
    text_score = cosine(profile_text(student), profile_text(alumnus))
    same_department = bool(student.department_id) and student.department_id == alumnus.department_id
    score = (WEIGHTS["skills"] * skill_score + WEIGHTS["text"] * text_score
             + WEIGHTS["department"] * same_department + WEIGHTS["mentoring"] * alumnus.open_to_mentoring)
    reasons = []
    if shared:
        reasons.append(f"{len(shared)} shared skill{'s' if len(shared) > 1 else ''}: {', '.join(shared[:4])}")
    if same_department:
        reasons.append("same department")
    if text_score >= 0.15:
        reasons.append("similar interests in their profile")
    if alumnus.open_to_mentoring:
        reasons.append("open to mentoring")
    return {"score": round(min(score, 1.0), 3), "shared_skills": shared, "reasons": reasons}


def top_alumni(student, alumni, limit=5, minimum=0.1):
    ranked = [(similarity(student, alumnus), alumnus) for alumnus in alumni if alumnus.user_id != student.user_id]
    ranked = [item for item in ranked if item[0]["score"] >= minimum]
    ranked.sort(key=lambda item: -item[0]["score"])
    return ranked[:limit]


def top_students(alumnus, students, limit=5, minimum=0.3):
    ranked = [(similarity(student, alumnus), student) for student in students]
    ranked = [item for item in ranked if item[0]["score"] >= minimum]
    ranked.sort(key=lambda item: -item[0]["score"])
    return ranked[:limit]


def announce_matches(user):
    """Called when an account is approved: tell the right people about strong matches (in-app only)."""
    from flask import url_for

    from alumni_connect.directory import listed_alumni
    from alumni_connect.models import Profile
    from alumni_connect.notifications import notify

    if user.profile is None or not user.profile.skills.strip():
        return 0
    if user.role == "alumni":
        students = db.session.scalars(db.select(Profile).join(User).where(
            User.role == "student", User.is_approved.is_(True), User.is_active.is_(True),
            Profile.skills != "").limit(2000)).all()
        ranked = top_students(user.profile, students, limit=20, minimum=0.45)
        for result, student in ranked:
            why = result["reasons"][0] if result["reasons"] else "similar profile"
            notify(student.user, "match", f"Buddy found a new alumni match: {user.name} "
                   f"({round(result['score'] * 100)}% similar - {why})",
                   url_for("directory.detail", user_id=user.id))
        return len(ranked)
    if user.role == "student":
        ranked = top_alumni(user.profile, db.session.scalars(listed_alumni().limit(500)).all(), limit=3, minimum=0.2)
        if ranked:
            names = ", ".join(f"{alumnus.full_name} ({round(result['score'] * 100)}%)" for result, alumnus in ranked)
            notify(user, "match", f"Buddy matched you with similar alumni: {names}", url_for("directory.index"))
        return len(ranked)
    return 0


def questions_for(alumnus, limit=5):
    """Visible questions with no alumni reply yet, ranked by how well they fit the alumnus's skills and role."""
    unanswered = db.select(Question).where(Question.is_hidden.is_(False), ~Question.answers.any(db.and_(
        Answer.is_hidden.is_(False), Answer.author.has(User.role == "alumni")))).order_by(
        Question.created_at.desc()).limit(200)
    expertise = profile_text(alumnus)
    skills = skills_of(alumnus)
    ranked = []
    for question in db.session.scalars(unanswered):
        text = f"{question.title} {question.body} {question.topic}".lower()
        hits = [skill for skill in skills if skill in text]
        score = min(1.0, 0.6 * cosine(expertise, words(question.title, question.body, question.topic))
                    + 0.2 * len(hits))
        if score > 0:
            ranked.append((round(score, 3), hits, question))
    ranked.sort(key=lambda item: -item[0])
    return ranked[:limit]
