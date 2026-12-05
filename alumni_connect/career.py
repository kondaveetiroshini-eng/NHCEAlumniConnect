"""Career-path and mentor suggestions, fetched from the ML service (ml_service/).

The site never depends on it: if the service is off or slow, pages show a short
"temporarily unavailable" note and everything else keeps working.
"""

import json
import logging
import urllib.error
import urllib.request

from flask import current_app
from sqlalchemy import case

from alumni_connect.extensions import db
from alumni_connect.models import Answer, Connection
from ml.catalog import ROLES

log = logging.getLogger(__name__)
TIMEOUT_SECONDS = 3


def call_service(path, payload=None):
    """POST payload (or GET when payload is None) to the ML service; None if it is off or fails."""
    base = current_app.config.get("ML_SERVICE_URL") or ""
    if not base.startswith(("http://", "https://")):
        return None
    headers = {"Content-Type": "application/json"}
    if current_app.config.get("ML_SERVICE_API_KEY"):
        headers["X-API-Key"] = current_app.config["ML_SERVICE_API_KEY"]
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(base.rstrip("/") + path, data=data, headers=headers,
                                     method="GET" if payload is None else "POST")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # nosec B310 - URL from config
            return json.load(response)
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        log.warning("ML service call %s failed: %s", path, error)
        return None


def profile_values(profile):
    """The student fields the models use, in the shape ml_service expects."""
    return {"department": profile.department.name if profile.department else "", "skills": profile.skills or "",
            "graduation_year": profile.graduation_year, "cgpa": profile.cgpa,
            "internships": profile.internships or 0, "projects": profile.projects or 0,
            "certifications": profile.certifications or 0}


def match_level(probability):
    if probability >= 0.7:
        return "Strong match", "match-strong"
    if probability >= 0.5:
        return "Moderate match", "match-moderate"
    return "Low match", "match-low"


def career_path(values, user_id, target_role=None):
    if not values["skills"].strip():
        return {"state": "needs_skills"}
    result = call_service("/career-path", values | {"user_id": user_id, "target_role": target_role})
    if result is None:
        return {"state": "unavailable"}
    return {"state": "ok", **result}


def alumni_stats(user_ids):
    """How many requests each alumnus has answered/accepted, and their forum answers."""
    answered = db.session.execute(
        db.select(Connection.alumni_id, db.func.count(Connection.id),
                  db.func.sum(case((Connection.status == "accepted", 1), else_=0)))
        .where(Connection.alumni_id.in_(user_ids), Connection.status.in_(("accepted", "declined")))
        .group_by(Connection.alumni_id)).all()
    answers = db.session.execute(
        db.select(Answer.author_id, db.func.count(Answer.id))
        .where(Answer.author_id.in_(user_ids), Answer.is_hidden.is_(False)).group_by(Answer.author_id)).all()
    stats = {user_id: {"prior_answered": 0, "prior_accepted": 0, "forum_answers": 0} for user_id in user_ids}
    for user_id, total, accepted in answered:
        stats[user_id].update(prior_answered=int(total), prior_accepted=int(accepted or 0))
    for user_id, total in answers:
        stats[user_id]["forum_answers"] = int(total)
    return stats


def candidate(profile, stats):
    return {"alumni_id": profile.user_id, "department": profile.department.name if profile.department else "",
            "graduation_year": profile.graduation_year, "skills": profile.skills or "",
            "job_title": profile.job_title or "", "open_to_mentoring": profile.open_to_mentoring,
            **stats[profile.user_id]}


def mentor_suggestions(student_profile, user_id, alumni_profiles, role=None):
    """Top 5 alumni for the student's career goal (their top predicted role unless one is chosen)."""
    values = profile_values(student_profile)
    if not values["skills"].strip():
        return {"state": "needs_skills"}
    if role not in ROLES:
        career = career_path(values, user_id)
        if career["state"] != "ok":
            return career
        role = career["predictions"][0]["role"]
    if not alumni_profiles:
        return {"state": "no_alumni", "role": role}
    stats = alumni_stats([profile.user_id for profile in alumni_profiles])
    payload = {"student": values, "user_id": user_id, "role": role, "limit": 5,
               "candidates": [candidate(profile, stats) for profile in alumni_profiles]}
    result = call_service("/mentors", payload)
    fallback = result is not None and not result["mentors"]
    if fallback:
        result = call_service("/mentors", payload | {"role": None})
    if result is None:
        return {"state": "unavailable"}
    by_id = {profile.user_id: profile for profile in alumni_profiles}
    mentors = [{"profile": by_id[item["alumni_id"]], "probability": item["match_probability"],
                "reasons": item["reasons"], "level": match_level(item["match_probability"])}
               for item in result["mentors"] if item["alumni_id"] in by_id]
    return {"state": "ok", "role": role, "fallback": fallback, "mentors": mentors}


def match_scores(student_profile, user_id, alumni_profiles):
    """Match % for each alumnus on one page of the list: {user_id: {"probability", "level"}}."""
    values = profile_values(student_profile)
    if not alumni_profiles or not values["skills"].strip():
        return {}
    stats = alumni_stats([profile.user_id for profile in alumni_profiles])
    result = call_service("/mentors", {"student": values, "user_id": user_id, "limit": len(alumni_profiles),
                                       "candidates": [candidate(profile, stats) for profile in alumni_profiles]})
    if result is None:
        return {}
    return {item["alumni_id"]: {"probability": item["match_probability"],
                                "level": match_level(item["match_probability"])} for item in result["mentors"]}


def match_for(student_profile, user_id, alumni_profile):
    """Match % for one alumnus, shown before the student sends a connection request."""
    stats = alumni_stats([alumni_profile.user_id])
    result = call_service("/match", {"student": profile_values(student_profile), "user_id": user_id,
                                     "alumnus": candidate(alumni_profile, stats)})
    if result is None:
        return None
    return {"probability": result["match_probability"], "reasons": result["reasons"],
            "level": match_level(result["match_probability"])}
