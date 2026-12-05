"""FastAPI service that serves the champion career-path and mentor-match models.

    .\\.venv\\Scripts\\uvicorn.exe ml_service.main:app --port 8000      then open http://127.0.0.1:8000/docs

The service only predicts; training happens in ml/train_*.py. The calling app sends the
profiles, so the service needs no access to app data, but every prediction it serves is
written to the prediction_log table for drift monitoring. If ML_SERVICE_API_KEY is set,
every request must send it in the X-API-Key header.
"""

import logging
import math
import os
import secrets
from contextlib import asynccontextmanager
from dataclasses import dataclass

import mlflow
import pandas as pd
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from sqlalchemy import create_engine, insert

from alumni_connect.models import PredictionLog, utcnow
from ml import tracking
from ml.catalog import ROLE_SKILLS
from ml.data import normalize_skills, title_to_role
from ml.features import career_features, mentor_features
from ml_service.schemas import (AlumniCandidate, CareerRequest, CareerResponse, MatchRequest, MatchResponse,
                                MentorMatch, MentorsRequest, MentorsResponse, RoleProbability, SkillGap,
                                StudentProfile)

CAREER_MODEL = "career-path-model"
MENTOR_MODEL = "mentor-match-model"
log = logging.getLogger("ml_service")


@dataclass
class LoadedModel:
    model: object
    version: str


class ModelStore:
    """The champion models, loaded once and kept in memory (like a singleton service)."""

    def __init__(self, career=None, mentor=None):
        self.career, self.mentor = career, mentor

    def load_champions(self):
        mlflow.set_tracking_uri(tracking.tracking_uri())
        self.career, self.mentor = load_champion(CAREER_MODEL), load_champion(MENTOR_MODEL)

    def info(self):
        return {name: {"version": loaded.version if loaded else None, "loaded": loaded is not None}
                for name, loaded in ((CAREER_MODEL, self.career), (MENTOR_MODEL, self.mentor))}


def load_champion(name):
    version, _ = tracking.champion(name)
    if version is None:
        log.warning("No champion for %s yet - train it first.", name)
        return None
    return LoadedModel(mlflow.sklearn.load_model(f"models:/{name}@{tracking.CHAMPION}"), str(version.version))


class PredictionLogger:
    """Writes served predictions to prediction_log. A logging failure never breaks a prediction."""

    def __init__(self, database_uri):
        self.engine = create_engine(database_uri, pool_pre_ping=True) if database_uri else None

    def write(self, model_name, version, user_id, rows):
        if self.engine is None or not rows:
            return
        records = [{"created_at": utcnow(), "model_name": model_name, "model_version": version, "user_id": user_id,
                    "features": json_safe(features), "output": json_safe(output)} for features, output in rows]
        try:
            with self.engine.begin() as connection:
                connection.execute(insert(PredictionLog.__table__), records)
        except Exception:
            log.exception("Could not write to prediction_log")


def default_log_uri():
    if os.environ.get("ML_LOG_DATABASE_URI"):
        return os.environ["ML_LOG_DATABASE_URI"]
    try:
        from alumni_connect.config import load_config
        return load_config()["SQLALCHEMY_DATABASE_URI"]
    except Exception as error:
        log.warning("Prediction logging disabled: %s", error)
        return None


def json_safe(record):
    return {key: None if isinstance(value, float) and math.isnan(value) else value for key, value in record.items()}


def require_api_key(x_api_key: str | None = Header(None)):
    expected = os.environ.get("ML_SERVICE_API_KEY")
    if expected and not (x_api_key and secrets.compare_digest(x_api_key, expected)):
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key header.")


def required(loaded, script):
    if loaded is None:
        raise HTTPException(status_code=503, detail=f"Model not available yet. Run: python -m ml.{script}")
    return loaded


def number_or_nan(value):
    return float(value) if value is not None else float("nan")


def student_frame(student: StudentProfile, skills):
    return pd.DataFrame([{"department": student.department or "Unknown", "skill_list": skills,
                          "cgpa": number_or_nan(student.cgpa), "internships": student.internships,
                          "projects": student.projects, "certifications": student.certifications}])


def skill_gaps(model, student, skills, role, limit=3):
    """What-if analysis: re-score with each missing skill of the role added; keep the biggest gains."""
    missing = [skill for skill in ROLE_SKILLS.get(role, ()) if skill not in skills]
    if not missing:
        return []
    column = list(model.classes_).index(role)
    current = model.predict_proba(career_features(student_frame(student, skills)))[0][column]
    trial = pd.concat([student_frame(student, skills + [skill]) for skill in missing], ignore_index=True)
    improved = model.predict_proba(career_features(trial))[:, column]
    ranked = sorted(zip(missing, improved), key=lambda item: -item[1])[:limit]
    return [SkillGap(skill=skill, new_probability=round(float(value), 4), gain=round(float(value - current), 4))
            for skill, value in ranked if value > current]


def pair_frame(student: StudentProfile, candidates: list[AlumniCandidate], note):
    student_skills = normalize_skills(student.skills)
    return pd.DataFrame([{
        "student_department": student.department, "student_year": number_or_nan(student.graduation_year),
        "student_skills": student_skills, "alumni_department": candidate.department,
        "alumni_year": number_or_nan(candidate.graduation_year), "alumni_skills": normalize_skills(candidate.skills),
        "open_to_mentoring": int(candidate.open_to_mentoring), "alumni_forum_answers": candidate.forum_answers,
        "alumni_prior_answered": candidate.prior_answered,
        "alumni_prior_accepted": min(candidate.prior_accepted, candidate.prior_answered), "note": note,
    } for candidate in candidates])


def reasons(pair, features):
    shared = sorted(set(pair["student_skills"]) & set(pair["alumni_skills"]))
    result = ["Same department" if features["same_department"] else "Different department",
              f"{len(shared)} shared skill{'s' if len(shared) != 1 else ''}: {', '.join(shared[:5])}"
              if shared else "No shared skills",
              "Open to mentoring" if features["open_to_mentoring"] else "Not marked as open to mentoring"]
    if pair["alumni_prior_answered"] >= 3:
        result.append(f"Accepted {pair['alumni_prior_accepted']} of {pair['alumni_prior_answered']} earlier requests")
    return result


def score_pairs(loaded, student, candidates, note):
    pairs = pair_frame(student, candidates, note)
    features = mentor_features(pairs)
    probabilities = loaded.model.predict_proba(features)[:, list(loaded.model.classes_).index(1)]
    matches = [MentorMatch(alumni_id=candidate.alumni_id, role=title_to_role(candidate.job_title),
                           match_probability=round(float(probability), 4),
                           reasons=reasons(pairs.iloc[index], features.iloc[index]))
               for index, (candidate, probability) in enumerate(zip(candidates, probabilities))]
    return matches, features


def create_app(store=None, prediction_logger=None):
    @asynccontextmanager
    async def lifespan(app):
        if app.state.store.career is None and app.state.store.mentor is None:
            app.state.store.load_champions()
        if app.state.prediction_log is None:
            app.state.prediction_log = PredictionLogger(default_log_uri())
        yield

    app = FastAPI(title="AlumniConnect ML service", version="1.0", lifespan=lifespan,
                  description="Career-path prediction and mentor matching for AlumniConnect.",
                  dependencies=[Depends(require_api_key)])
    app.state.store = store or ModelStore()
    app.state.prediction_log = prediction_logger

    @app.get("/health")
    def health(request: Request):
        return {"status": "ok", "models": request.app.state.store.info()}

    @app.get("/model-info")
    def model_info(request: Request):
        store = request.app.state.store
        info = store.info()
        if store.career:
            info[CAREER_MODEL]["roles"] = list(store.career.model.classes_)
        return info

    @app.post("/reload")
    def reload_models(request: Request):
        """Load the current champions from MLflow (after retraining promotes a new version)."""
        request.app.state.store.load_champions()
        return request.app.state.store.info()

    @app.post("/career-path", response_model=CareerResponse)
    def career_path(body: CareerRequest, request: Request):
        loaded = required(request.app.state.store.career, "train_career")
        skills = normalize_skills(body.skills)
        if not skills:
            raise HTTPException(status_code=422, detail="Add at least one skill to get a career prediction.")
        features = career_features(student_frame(body, skills))
        probabilities = loaded.model.predict_proba(features)[0]
        ranked = sorted(zip(loaded.model.classes_, probabilities), key=lambda item: -item[1])
        target = body.target_role if body.target_role in loaded.model.classes_ else ranked[0][0]
        response = CareerResponse(
            model_version=loaded.version,
            predictions=[RoleProbability(role=role, probability=round(float(value), 4)) for role, value in ranked[:3]],
            target_role=target, skill_gaps=skill_gaps(loaded.model, body, skills, target))
        request.app.state.prediction_log.write(
            CAREER_MODEL, loaded.version, body.user_id,
            [(features.iloc[0].to_dict(), {p.role: p.probability for p in response.predictions})])
        return response

    @app.post("/mentors", response_model=MentorsResponse)
    def mentors(body: MentorsRequest, request: Request):
        loaded = required(request.app.state.store.mentor, "train_mentor")
        candidates = [candidate for candidate in body.candidates
                      if body.role is None or title_to_role(candidate.job_title) == body.role]
        if not candidates:
            return MentorsResponse(model_version=loaded.version, mentors=[])
        matches, features = score_pairs(loaded, body.student, candidates, body.note)
        order = sorted(range(len(matches)), key=lambda index: -matches[index].match_probability)[:body.limit]
        request.app.state.prediction_log.write(
            MENTOR_MODEL, loaded.version, body.user_id,
            [(features.iloc[index].to_dict(), {"alumni_id": matches[index].alumni_id,
                                               "match_probability": matches[index].match_probability})
             for index in order])
        return MentorsResponse(model_version=loaded.version, mentors=[matches[index] for index in order])

    @app.post("/match", response_model=MatchResponse)
    def match(body: MatchRequest, request: Request):
        loaded = required(request.app.state.store.mentor, "train_mentor")
        matches, features = score_pairs(loaded, body.student, [body.alumnus], body.note)
        request.app.state.prediction_log.write(
            MENTOR_MODEL, loaded.version, body.user_id,
            [(features.iloc[0].to_dict(), {"alumni_id": body.alumnus.alumni_id,
                                           "match_probability": matches[0].match_probability})])
        return MatchResponse(model_version=loaded.version, **matches[0].model_dump())

    return app


app = create_app()
