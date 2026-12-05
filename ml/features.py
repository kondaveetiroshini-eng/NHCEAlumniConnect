"""Feature engineering: turn cleaned profiles into model inputs.

Two feature sets let us prove feature engineering helps:
  basic        department + CGPA + internships/projects/certifications
  engineered   basic + skills as one column per skill + skill counts
"""

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.catalog import GENAI_SKILLS

BASIC_NUMERIC = ["cgpa", "internships", "projects", "certifications"]
ENGINEERED_NUMERIC = BASIC_NUMERIC + ["skill_count", "genai_skill_count"]
FEATURE_SETS = ("basic", "engineered")


def split_skills(text):
    """Tokenizer for the skills column; module-level so saved models can be reloaded."""
    return [skill for skill in text.split("|") if skill]


def career_features(frame):
    """Model input table for the career-path model (one row per person). Numbers are floats so
    missing values at prediction time do not break the saved model's input schema."""
    skills = frame["skill_list"]
    return pd.DataFrame({
        "department": frame["department"].astype(str),
        "skills_text": skills.map("|".join),
        "cgpa": frame["cgpa"].astype(float),
        "internships": frame["internships"].astype(float),
        "projects": frame["projects"].astype(float),
        "certifications": frame["certifications"].astype(float),
        "skill_count": skills.str.len().astype(float),
        "genai_skill_count": skills.map(lambda items: sum(skill in GENAI_SKILLS for skill in items)).astype(float),
    })


def career_preprocessor(feature_set):
    numeric = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])
    department = OneHotEncoder(handle_unknown="ignore")
    if feature_set == "basic":
        return ColumnTransformer([("department", department, ["department"]),
                                  ("numeric", numeric, BASIC_NUMERIC)])
    skills = CountVectorizer(tokenizer=split_skills, token_pattern=None, lowercase=False, binary=True)
    return ColumnTransformer([("department", department, ["department"]),
                              ("skills", skills, "skills_text"),
                              ("numeric", numeric, ENGINEERED_NUMERIC)])


def feature_names(preprocessor):
    return [name.split("__", 1)[1] for name in preprocessor.get_feature_names_out()]


# ---- Model B: mentor match (one row per student-alumnus pair) ----
MENTOR_BASIC = ["same_department", "open_to_mentoring", "year_gap"]
MENTOR_ENGINEERED = MENTOR_BASIC + ["shared_skills", "skill_overlap", "alumni_accept_rate",
                                    "alumni_prior_requests", "alumni_forum_answers", "note_length",
                                    "note_mentions_shared_skill"]


def mentor_features(pairs):
    """Turn (student, alumnus, request) rows into numbers the model can learn from."""
    shared = [set(student) & set(alumni) for student, alumni in zip(pairs["student_skills"], pairs["alumni_skills"])]
    union = [len(set(student) | set(alumni)) for student, alumni in zip(pairs["student_skills"], pairs["alumni_skills"])]
    notes = pairs["note"].fillna("").astype(str)
    prior_answered = pairs["alumni_prior_answered"].astype(float)
    return pd.DataFrame({
        "same_department": (pairs["student_department"] == pairs["alumni_department"]).astype(float),
        "open_to_mentoring": pairs["open_to_mentoring"].astype(float),
        "year_gap": (pairs["student_year"] - pairs["alumni_year"]).astype(float),
        "shared_skills": [float(len(items)) for items in shared],
        "skill_overlap": [len(items) / size if size else 0.0 for items, size in zip(shared, union)],
        # Smoothed so an alumnus with no history starts at 50% instead of 0% or 100%.
        "alumni_accept_rate": (pairs["alumni_prior_accepted"].astype(float) + 1) / (prior_answered + 2),
        "alumni_prior_requests": prior_answered,
        "alumni_forum_answers": pairs["alumni_forum_answers"].astype(float),
        "note_length": notes.str.len().astype(float),
        "note_mentions_shared_skill": [float(any(skill in note.lower() for skill in items))
                                       for note, items in zip(notes, shared)],
    }, index=pairs.index)


def mentor_preprocessor(feature_set):
    columns = MENTOR_BASIC if feature_set == "basic" else MENTOR_ENGINEERED
    numeric = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])
    return ColumnTransformer([("numeric", numeric, columns)])
