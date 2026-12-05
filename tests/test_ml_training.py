import mlflow
import pandas as pd
import pytest

from ml import tracking
from ml.data import clean_alumni, clean_students, normalize_skills, title_to_role
from ml.features import career_features, career_preprocessor
from ml.synth import generate
from ml.train_career import MODEL_NAME, train


def test_normalize_skills_merges_spellings_and_duplicates():
    assert normalize_skills(" Py, ML ,k8s; python,  Machine   Learning,") == [
        "python", "machine learning", "kubernetes"]
    assert normalize_skills(None) == []


@pytest.mark.parametrize("title, role", [
    ("SDE-2", "Backend Developer"),
    ("Senior Software Engineer", "Backend Developer"),
    ("Embedded Systems Lead", "Embedded Systems Engineer"),
    ("Sr. Data Engineer", "Data Engineer"),
    ("Product Manager", None),
])
def test_job_titles_map_to_roles(title, role):
    assert title_to_role(title) == role


def test_cleaning_drops_bad_rows_and_reports_them():
    raw = pd.DataFrame([
        {"department": "Mechanical Engineering", "graduation_year": 2015, "cgpa": 8.0, "internships": 1,
         "projects": 2, "certifications": 0, "skills": "CAD, solidworks", "job_title": "CAD Engineer"},
        {"department": "Mechanical Engineering", "graduation_year": 2099, "cgpa": 7.0, "internships": 0,
         "projects": 1, "certifications": 0, "skills": "cad", "job_title": "CAD Engineer"},
        {"department": "", "graduation_year": 2016, "cgpa": 42, "internships": -3,
         "projects": 1, "certifications": 0, "skills": "Python", "job_title": "Python Developer"},
        {"department": "Mechanical Engineering", "graduation_year": 2016, "cgpa": 7.5, "internships": 0,
         "projects": 1, "certifications": 0, "skills": "", "job_title": "CAD Engineer"},
        {"department": "Mechanical Engineering", "graduation_year": 2016, "cgpa": 7.5, "internships": 0,
         "projects": 1, "certifications": 0, "skills": "cad", "job_title": "Astronaut"},
    ])
    clean, report = clean_alumni(raw)
    assert report == {"rows_in": 5, "dropped_bad_graduation_year": 1, "dropped_no_skills": 1,
                      "dropped_unknown_job_title": 1, "missing_cgpa_left_for_imputation": 1, "rows_out": 2}
    assert clean["role"].tolist() == ["Mechanical Design Engineer", "Backend Developer"]
    assert clean.loc[1, "department"] == "Unknown" and clean.loc[1, "internships"] == 0


def test_students_may_graduate_in_future_years():
    raw = pd.DataFrame([{"department": "Computer Science and Engineering", "graduation_year": 2028,
                         "cgpa": "", "internships": 0, "projects": 0, "certifications": 0, "skills": "JS"}])
    clean, report = clean_students(raw)
    assert report["rows_out"] == 1 and clean.loc[0, "skill_list"] == ["javascript"]


def test_engineered_features_add_one_column_per_skill():
    frame = pd.DataFrame({"department": ["A", "B"], "skill_list": [["python", "llm"], ["cad"]],
                          "cgpa": [8.0, None], "internships": [1, 0], "projects": [2, 1], "certifications": [0, 1]})
    features = career_features(frame)
    assert features["genai_skill_count"].tolist() == [1, 0]
    basic = career_preprocessor("basic").fit_transform(features)
    engineered = career_preprocessor("engineered").fit_transform(features)
    assert engineered.shape[1] == basic.shape[1] + 3 + 2  # 3 skills + 2 skill counts


def test_training_logs_runs_and_registers_champion(tmp_path, monkeypatch):
    generate(seed=3, out_dir=tmp_path / "raw")
    monkeypatch.setattr(tracking, "ARTIFACT_ROOT", tmp_path / "artifacts")
    uri = f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}"
    options = {"include_app": False, "algorithms": ["LogisticRegression"], "folds": 2,
               "tracking_uri": uri, "data_folder": tmp_path / "raw"}

    results = train(**options)
    scores = {result["feature_set"]: result["test_macro_f1"] for result in results}
    assert scores["engineered"] > scores["basic"] + 0.3
    version, metrics = tracking.champion(MODEL_NAME)
    assert int(version.version) == 1 and metrics["test_macro_f1"] == pytest.approx(scores["engineered"])

    train(**options)  # same data and seed: not better, so the champion must stay version 1
    assert int(tracking.champion(MODEL_NAME)[0].version) == 1
    model = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}@champion")
    assert len(model.classes_) == 9
