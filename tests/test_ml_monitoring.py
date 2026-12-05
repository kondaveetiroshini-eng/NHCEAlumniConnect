import json

import pandas as pd
import pytest
from sqlalchemy import create_engine

from alumni_connect import career
from alumni_connect.extensions import db
from alumni_connect.models import Connection, PredictionLog
from ml import drift, export_app_data, retrain, status, tracking
from ml.data import collect_connections
from ml.features import career_features
from ml.synth import generate
from ml.train_career import MODEL_NAME as CAREER_MODEL


@pytest.fixture
def reports(tmp_path, monkeypatch):
    monkeypatch.setenv("ML_REPORTS_DIR", str(tmp_path / "reports"))
    return tmp_path / "reports"


@pytest.fixture(scope="module")
def raw(tmp_path_factory):
    folder = tmp_path_factory.mktemp("raw")
    generate(seed=9, drift=True, out_dir=folder)
    return folder


def test_psi_is_small_for_same_data_and_large_for_shifted_data():
    base = pd.Series(range(1000)) % 100
    assert drift.psi(base, base) < 0.01
    assert drift.psi(base, base + 40) > drift.PSI_DRIFT
    assert drift.psi(pd.Series(["a"] * 90 + ["b"] * 10), pd.Series(["a"] * 40 + ["b"] * 60)) > drift.PSI_DRIFT


def career_rows(folder, name, count):
    from ml.data import clean_students, read_csv
    students, _ = clean_students(read_csv(name, folder))
    return career_features(students).head(count)


def test_career_drift_flags_new_genai_batch_but_not_old_data(raw, tmp_path):
    empty_app = tmp_path / "no-app"
    stable = drift.check_career(career_rows(raw, "students", 200), raw, empty_app)
    assert not [row for row in stable["features"] if row["status"] == "drift"]
    shifted = drift.check_career(career_rows(raw, "students_drift", 200), raw, empty_app)
    drifted = {row["feature"] for row in shifted["features"] if row["status"] == "drift"}
    assert "genai_skill_count" in drifted
    assert shifted["skill_changes"][0]["current_share"] > shifted["skill_changes"][0]["reference_share"]


def test_mentor_drift_sees_busier_alumni(raw, tmp_path):
    result = drift.acceptance_shift(raw, tmp_path / "no-app")
    assert result["status"] == "drift" and result["recent_acceptance_rate"] < result["reference_acceptance_rate"]


def test_check_reads_prediction_log_and_needs_enough_rows(raw, tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'log.db').as_posix()}")
    db.metadata.create_all(engine, tables=[db.metadata.tables["users"], PredictionLog.__table__])
    uri = str(engine.url)
    assert drift.check("career", uri, raw, tmp_path)["state"] == "not_enough_data"
    rows = career_rows(raw, "students_drift", 120).to_dict("records")
    with engine.begin() as connection:
        connection.execute(PredictionLog.__table__.insert(), [
            {"created_at": pd.Timestamp("2026-11-01"), "model_name": CAREER_MODEL, "model_version": "1",
             "features": {key: (None if pd.isna(value) else value) for key, value in row.items()}, "output": {}}
            for row in rows])
    result = drift.check("career", uri, raw, tmp_path)
    assert result["state"] == "drift" and result["current_rows"] == 120


def test_save_writes_status_file_and_html_report(reports, tmp_path, monkeypatch):
    monkeypatch.setattr(tracking, "ARTIFACT_ROOT", tmp_path / "artifacts")
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}")
    result = {"model": CAREER_MODEL, "checked_at": "now", "current_rows": 50, "reference_rows": 400,
              "state": "drift", "drift_detected": True,
              "features": [{"feature": "cgpa", "psi": 0.3, "status": "drift"}]}
    drift.save({"career": result})
    assert status.read_json(status.DRIFT_FILE)["career"]["state"] == "drift"
    assert "Drift report" in (reports / "drift_career.html").read_text(encoding="utf-8")


def test_export_writes_app_rows_that_training_can_join(app, make_user, raw, tmp_path):
    student = make_user("student", skills="Python, SQL", graduation_year=2027)
    alumnus = make_user("alumni", skills="Python, AWS", job_title="Data Engineer", graduation_year=2018,
                        open_to_mentoring=True)
    db.session.add(Connection(student_id=student.id, alumni_id=alumnus.id, note="Hi, interested in python",
                              status="accepted", created_at=pd.Timestamp("2026-07-02"),
                              responded_at=pd.Timestamp("2026-07-03")))
    db.session.commit()
    counts = export_app_data.export(app, tmp_path / "app")
    assert counts == {"alumni.csv": 1, "students.csv": 1, "connections.csv": 1}
    assert f"app-{alumnus.id}" in (tmp_path / "app" / "alumni.csv").read_text(encoding="utf-8")
    pairs, report = collect_connections(raw, include_app=True, app_folder=tmp_path / "app")
    assert report["app_rows"] == 1 and (pairs["alumni_id"] == f"app-{alumnus.id}").sum() == 1


def test_retrain_compares_with_champion_and_records_decision(raw, reports, tmp_path, monkeypatch):
    monkeypatch.setattr(tracking, "ARTIFACT_ROOT", tmp_path / "artifacts")
    uri = f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}"
    monkeypatch.setattr("ml.train_mentor.ALGORITHMS", {"LogisticRegression": retrain.train_mentor.ALGORITHMS[
        "LogisticRegression"]})
    first = retrain.run(models=("mentor",), include_app=False, include_drift=False, data_folder=raw,
                        tracking_uri=uri, reload=False)[0]
    assert first["decision"] == "promoted" and first["champion_score"] is None
    second = retrain.run(models=("mentor",), reason="drift detected", include_app=False, include_drift=True,
                         data_folder=raw, tracking_uri=uri, reload=False)[0]
    assert second["previous_version"] == "1" and second["decision"] in ("promoted", "rejected")
    assert second["champion_score"] is not None
    history = status.read_json(status.HISTORY_FILE)
    assert [entry["reason"] for entry in history] == ["manual", "drift detected"]
    assert int(tracking.champion("mentor-match-model")[0].version) == (2 if second["decision"] == "promoted" else 1)


def test_admin_ml_page_shows_status_and_starts_jobs(client, login, make_user, reports, monkeypatch):
    status.write_json(status.DRIFT_FILE, {"career": {
        "model": CAREER_MODEL, "state": "drift", "checked_at": "2026-11-14T10:00:00", "current_rows": 80,
        "reference_rows": 500, "drift_detected": True,
        "features": [{"feature": "genai_skill_count", "psi": 0.9, "status": "drift"}],
        "skill_changes": [{"skill": "llm", "reference_share": 0.02, "current_share": 0.41}]}})
    status.append_history({"time": "2026-11-14T11:00:00", "time_utc": "2026-11-14T05:30:00", "model": CAREER_MODEL,
                           "reason": "manual", "metric": "test_macro_f1", "algorithm": "RandomForest",
                           "previous_version": "1", "challenger_version": "2", "champion_score": 0.9,
                           "challenger_score": 0.93, "decision": "promoted", "train_rows": 2000, "test_rows": 500})
    monkeypatch.setattr(career, "call_service", lambda path, payload=None: {
        "models": {CAREER_MODEL: {"version": "2", "loaded": True}}})
    started = []
    monkeypatch.setattr("alumni_connect.admin.subprocess.Popen", lambda args, **kwargs: started.append(args))
    monkeypatch.setattr("alumni_connect.admin.call_service", career.call_service)
    login(make_user("admin"))

    page = client.get("/admin/ml").get_data(as_text=True)
    assert "Version 2 (champion)" in page and "genai_skill_count" in page and "llm 2% &rarr; 41%" in page
    assert "v1 0.900 &rarr; 0.930" in page and "promoted" in page

    client.post("/admin/ml/run/retrain")
    assert started and started[0][1:3] == ["-m", "ml.retrain"]
    assert status.running_job()["job"] == "Retraining"
    response = client.post("/admin/ml/run/drift", follow_redirects=True)
    assert len(started) == 1 and "still running" in response.get_data(as_text=True)
    assert client.post("/admin/ml/run/anything").status_code == 404


def test_ml_page_is_admin_only(client, login, make_user, reports):
    login(make_user("student"))
    assert client.get("/admin/ml").status_code in (302, 403, 404)
    assert client.post("/admin/ml/run/retrain").status_code in (302, 403, 404)


def test_status_lock_expires(reports, monkeypatch):
    status.claim_lock("Retraining")
    assert status.running_job()["job"] == "Retraining"
    lock = json.loads((reports / status.LOCK_FILE).read_text())
    lock["started"] -= status.LOCK_MAX_AGE_SECONDS + 1
    (reports / status.LOCK_FILE).write_text(json.dumps(lock))
    assert status.running_job() is None
