import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select

from alumni_connect.extensions import db
from alumni_connect.models import PredictionLog
from ml.data import clean_alumni, collect_alumni, collect_connections
from ml.features import career_features, mentor_features
from ml.synth import generate
from ml.train_career import build_pipeline as career_pipeline
from ml.train_mentor import build_pipeline as mentor_pipeline
from ml_service.main import LoadedModel, ModelStore, PredictionLogger, create_app

STUDENT = {"department": "Computer Science and Engineering", "skills": "Python, SQL, Spark, Airflow",
           "graduation_year": 2027, "cgpa": 8.1, "internships": 1, "projects": 3, "certifications": 1}
PRIYA = {"alumni_id": 1, "department": "Computer Science and Engineering", "graduation_year": 2019,
         "skills": ["Python", "SQL", "Spark", "AWS"], "job_title": "Data Engineer", "open_to_mentoring": True,
         "forum_answers": 5, "prior_answered": 4, "prior_accepted": 4}
RAHUL = {"alumni_id": 2, "department": "Mechanical Engineering", "graduation_year": 2009, "skills": "CAD",
         "job_title": "Sr. Data Engineer", "open_to_mentoring": False, "prior_answered": 5, "prior_accepted": 0}
ARUN = {"alumni_id": 3, "department": "Computer Science and Engineering", "graduation_year": 2018,
        "skills": "Java, Spring Boot", "job_title": "SDE-2", "open_to_mentoring": True}


@pytest.fixture(scope="module")
def models(tmp_path_factory):
    folder = tmp_path_factory.mktemp("raw")
    generate(seed=11, out_dir=folder)
    alumni, _ = clean_alumni(collect_alumni(include_app=False, folder=folder)[0])
    career = career_pipeline("engineered", "LogisticRegression").fit(career_features(alumni), alumni["role"])
    pairs, _ = collect_connections(folder)
    mentor = mentor_pipeline("engineered", "LogisticRegression").fit(mentor_features(pairs), pairs["accepted"])
    return LoadedModel(career, "7"), LoadedModel(mentor, "3")


@pytest.fixture
def log_engine(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'log.db').as_posix()}")
    db.metadata.create_all(engine, tables=[db.metadata.tables["users"], PredictionLog.__table__])
    return engine


@pytest.fixture
def client(models, log_engine):
    logger = PredictionLogger(None)
    logger.engine = log_engine
    with TestClient(create_app(ModelStore(*models), logger)) as test_client:
        yield test_client


def logged(engine, model_name):
    with engine.connect() as connection:
        return connection.scalar(select(func.count()).select_from(PredictionLog.__table__)
                                 .where(PredictionLog.__table__.c.model_name == model_name))


def test_health_reports_loaded_versions(client):
    models = client.get("/health").json()["models"]
    assert models["career-path-model"] == {"version": "7", "loaded": True}
    assert models["mentor-match-model"]["version"] == "3"


def test_career_path_predicts_roles_and_skill_gaps(client, log_engine):
    body = client.post("/career-path", json=STUDENT | {"user_id": 9}).json()
    assert body["model_version"] == "7" and len(body["predictions"]) == 3
    assert body["predictions"][0]["role"] == "Data Engineer" == body["target_role"]
    assert all(gap["gain"] > 0 and gap["skill"] not in ("python", "sql") for gap in body["skill_gaps"])
    assert logged(log_engine, "career-path-model") == 1


def test_career_path_can_target_another_role(client):
    body = client.post("/career-path", json=STUDENT | {"target_role": "ML Engineer"}).json()
    assert body["target_role"] == "ML Engineer"
    assert {gap["skill"] for gap in body["skill_gaps"]} <= {"machine learning", "deep learning", "pytorch",
                                                            "mlops", "docker"}


@pytest.mark.parametrize("change", [{"skills": ""}, {"cgpa": 12}, {"skills": ["x"] * 51}, {"internships": -1}])
def test_career_path_rejects_invalid_input(client, change):
    assert client.post("/career-path", json=STUDENT | change).status_code == 422


def test_mentors_ranks_and_filters_by_role(client, log_engine):
    body = client.post("/mentors", json={"student": STUDENT, "role": "Data Engineer",
                                         "candidates": [RAHUL, PRIYA, ARUN]}).json()
    assert [mentor["alumni_id"] for mentor in body["mentors"]] == [1, 2]
    priya, rahul = body["mentors"]
    assert priya["match_probability"] > rahul["match_probability"]
    assert "Same department" in priya["reasons"] and "Not marked as open to mentoring" in rahul["reasons"]
    assert logged(log_engine, "mentor-match-model") == 2


def test_match_scores_one_alumnus_with_reasons(client):
    body = client.post("/match", json={"student": STUDENT, "alumnus": PRIYA,
                                       "note": "I am interested in spark and data pipelines."}).json()
    assert body["alumni_id"] == 1 and 0 < body["match_probability"] <= 1
    assert "3 shared skills: apache spark, python, sql" in body["reasons"]
    assert "Accepted 4 of 4 earlier requests" in body["reasons"]


def test_missing_model_returns_503(models):
    with TestClient(create_app(ModelStore(career=models[0]), PredictionLogger(None))) as client:
        response = client.post("/match", json={"student": STUDENT, "alumnus": PRIYA})
    assert response.status_code == 503 and "train_mentor" in response.json()["detail"]


def test_api_key_is_enforced_when_configured(client, monkeypatch):
    monkeypatch.setenv("ML_SERVICE_API_KEY", "s3cret")
    assert client.get("/health").status_code == 401
    assert client.get("/health", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/health", headers={"X-API-Key": "s3cret"}).status_code == 200
