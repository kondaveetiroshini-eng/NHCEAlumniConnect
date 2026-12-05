"""Data collection and preprocessing.

Collects alumni/student/connection records from the synthetic CSV files (ml/synth.py) and the
exported live app data (ml/export_app_data.py), then cleans them: skill spellings, job titles ->
roles, impossible values and empty profiles.
"""

from datetime import date

import numpy as np
import pandas as pd

from ml.catalog import SKILL_ALIASES, TITLE_KEYWORDS, TITLE_TO_ROLE
from ml.export_app_data import APP_DIR
from ml.synth import RAW_DIR

NUMERIC_COLUMNS = ("cgpa", "internships", "projects", "certifications")
# Ids are text so synthetic "12" and exported "app-12" can never be confused.
ID_TYPES = {"alumni_id": str, "student_id": str, "request_id": str}


def read_csv(name, folder=RAW_DIR, include_drift=False, app_folder=None):
    paths = [folder / f"{name}.csv"]
    if include_drift:
        paths.append(folder / f"{name}_drift.csv")
    if app_folder:
        paths.append(app_folder / f"{name}.csv")
    frames = [pd.read_csv(path, keep_default_na=False, na_values={"cgpa": [""]}, dtype=ID_TYPES)
              for path in paths if path.exists()]
    return pd.concat(frames, ignore_index=True)


def app_note(app_folder, name):
    path = app_folder / f"{name}.csv"
    if not path.exists():
        return "no app export found - run python -m ml.export_app_data"
    rows = max(0, sum(1 for _ in path.open(encoding="utf-8")) - 1)
    return f"{rows} app {name} rows from export"


def collect_alumni(include_drift=False, include_app=True, folder=RAW_DIR, app_folder=APP_DIR):
    """Synthetic alumni plus exported app alumni. Returns (frame, note about the app data)."""
    if not include_app:
        return read_csv("alumni", folder, include_drift), "app data not requested"
    return read_csv("alumni", folder, include_drift, app_folder), app_note(app_folder, "alumni")


def normalize_skills(text):
    """'Py, ML , k8s,python' -> ['python', 'machine learning', 'kubernetes']"""
    skills = []
    for part in str(text or "").replace(";", ",").split(","):
        skill = " ".join(part.strip().lower().split())
        skill = SKILL_ALIASES.get(skill, skill)
        if skill and skill not in skills:
            skills.append(skill)
    return skills


def title_to_role(title):
    title = " ".join(str(title or "").strip().lower().split())
    if title in TITLE_TO_ROLE:
        return TITLE_TO_ROLE[title]
    padded = f" {title} "
    return next((role for keyword, role in TITLE_KEYWORDS if keyword in padded), None)


def clean_profiles(frame, max_year_ahead, needs_role):
    """Shared cleaning for alumni and students. Returns (clean frame, report of what changed)."""
    report = {"rows_in": len(frame)}
    frame = frame.copy()
    frame["skill_list"] = frame["skills"].map(normalize_skills)
    for column in NUMERIC_COLUMNS:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame["graduation_year"] = pd.to_numeric(frame["graduation_year"], errors="coerce")

    bad_year = frame["graduation_year"].isna() | (frame["graduation_year"] > date.today().year + max_year_ahead)
    no_skills = frame["skill_list"].str.len() == 0
    report["dropped_bad_graduation_year"] = int(bad_year.sum())
    report["dropped_no_skills"] = int((no_skills & ~bad_year).sum())
    keep = ~bad_year & ~no_skills
    if needs_role:
        frame["role"] = frame["job_title"].map(title_to_role)
        unknown = frame["role"].isna() & keep
        report["dropped_unknown_job_title"] = int(unknown.sum())
        keep &= ~unknown
    frame = frame[keep].reset_index(drop=True)

    # CGPA must be 0-10; anything else is treated as missing and imputed inside the model pipeline.
    frame.loc[~frame["cgpa"].between(0, 10), "cgpa"] = float("nan")
    for column in ("internships", "projects", "certifications"):
        frame[column] = frame[column].fillna(0).clip(lower=0, upper=20).astype(int)
    frame["department"] = frame["department"].fillna("Unknown").replace("", "Unknown")
    report["missing_cgpa_left_for_imputation"] = int(frame["cgpa"].isna().sum())
    report["rows_out"] = len(frame)
    return frame, report


def clean_alumni(frame):
    return clean_profiles(frame, max_year_ahead=0, needs_role=True)


def clean_students(frame):
    return clean_profiles(frame, max_year_ahead=5, needs_role=False)


def add_alumni_history(connections):
    """For each request, how the alumnus answered *earlier* requests (answered before this one was sent).

    Using only past answers avoids leakage: the model never sees an outcome from the future.
    """
    answered = connections[connections["status"].isin(["accepted", "declined"])]
    history = {}
    for alumni_id, group in answered.sort_values("responded_at").groupby("alumni_id"):
        history[alumni_id] = (group["responded_at"].to_numpy(), (group["status"] == "accepted").cumsum().to_numpy())
    prior_answered, prior_accepted = [], []
    for alumni_id, created in zip(connections["alumni_id"], connections["created_at"]):
        times, accepted_so_far = history.get(alumni_id, (np.array([], dtype="datetime64[ns]"), np.array([])))
        count = int(np.searchsorted(times, np.datetime64(created), side="left"))
        prior_answered.append(count)
        prior_accepted.append(int(accepted_so_far[count - 1]) if count else 0)
    connections = connections.copy()
    connections["alumni_prior_answered"] = prior_answered
    connections["alumni_prior_accepted"] = prior_accepted
    return connections


def collect_connections(folder=RAW_DIR, include_drift=False, include_app=False, app_folder=APP_DIR):
    """Answered connection requests joined with both profiles. Returns (pairs, cleaning report).

    With include_app, real accept/decline decisions exported from the app are learned from too.
    """
    app = app_folder if include_app else None
    students, _ = clean_students(read_csv("students", folder, include_drift, app))
    alumni, _ = clean_profiles(read_csv("alumni", folder, include_drift, app), max_year_ahead=0, needs_role=False)
    connections = read_csv("connections", folder, include_drift, app)
    report = {"rows_in": len(connections)}
    if include_app:
        report["app_rows"] = int((connections["batch"] == "app").sum())
    for column in ("created_at", "responded_at"):
        connections[column] = pd.to_datetime(connections[column].replace("", None))
    connections = add_alumni_history(connections)

    answered = connections[connections["status"].isin(["accepted", "declined"])]
    report["dropped_pending"] = len(connections) - len(answered)
    student_columns = students[["student_id", "department", "graduation_year", "skill_list"]].rename(
        columns={"department": "student_department", "graduation_year": "student_year",
                 "skill_list": "student_skills"})
    alumni_columns = alumni[["alumni_id", "department", "graduation_year", "skill_list", "open_to_mentoring",
                             "forum_answers"]].rename(
        columns={"department": "alumni_department", "graduation_year": "alumni_year",
                 "skill_list": "alumni_skills", "forum_answers": "alumni_forum_answers"})
    pairs = (answered.merge(student_columns, on="student_id", how="inner")
             .merge(alumni_columns, on="alumni_id", how="inner"))
    report["dropped_missing_profile"] = len(answered) - len(pairs)
    pairs["accepted"] = (pairs["status"] == "accepted").astype(int)
    pairs = pairs.sort_values("created_at").reset_index(drop=True)
    report["rows_out"] = len(pairs)
    report["acceptance_rate"] = round(float(pairs["accepted"].mean()), 3)
    return pairs, report


def print_report(title, report):
    print(f"{title}: " + ", ".join(f"{key.replace('_', ' ')} {value}" for key, value in report.items()))
