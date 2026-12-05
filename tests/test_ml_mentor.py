import pandas as pd
import pytest

from ml import tracking
from ml.data import add_alumni_history, collect_connections
from ml.features import MENTOR_ENGINEERED, mentor_features
from ml.synth import generate
from ml.train_mentor import MODEL_NAME, precision_at_top, train


def test_alumni_history_only_counts_answers_given_before_the_request():
    connections = pd.DataFrame({
        "alumni_id": [7, 7, 7, 8],
        "status": ["accepted", "declined", "accepted", "accepted"],
        "created_at": pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-10", "2025-01-10"]),
        "responded_at": pd.to_datetime(["2025-01-03", "2025-01-12", "2025-01-11", "2025-01-11"]),
    })
    history = add_alumni_history(connections)
    assert history["alumni_prior_answered"].tolist() == [0, 0, 1, 0]
    assert history["alumni_prior_accepted"].tolist() == [0, 0, 1, 0]


def test_mentor_features_describe_the_pair():
    pairs = pd.DataFrame({
        "student_department": ["CSE"], "alumni_department": ["CSE"], "open_to_mentoring": [1],
        "student_year": [2027], "alumni_year": [2019],
        "student_skills": [["python", "sql", "react"]], "alumni_skills": [["python", "sql", "aws"]],
        "alumni_prior_answered": [3], "alumni_prior_accepted": [3], "alumni_forum_answers": [4],
        "note": ["I am interested in python and would value your guidance."],
    })
    row = mentor_features(pairs).iloc[0]
    assert list(row.index) == MENTOR_ENGINEERED
    assert row["same_department"] == 1 and row["year_gap"] == 8 and row["shared_skills"] == 2
    assert row["skill_overlap"] == pytest.approx(2 / 4)
    assert row["alumni_accept_rate"] == pytest.approx(4 / 5)
    assert row["note_mentions_shared_skill"] == 1


def test_precision_at_top_uses_highest_scores():
    import numpy as np
    assert precision_at_top(pd.Series([1, 0, 0, 0, 1]), np.array([0.9, 0.8, 0.1, 0.2, 0.3]), share=0.4) == 0.5


def test_mentor_training_compares_and_registers_champion(tmp_path, monkeypatch):
    generate(seed=5, out_dir=tmp_path / "raw")
    pairs, report = collect_connections(tmp_path / "raw")
    assert report["rows_out"] == len(pairs) and pairs["created_at"].is_monotonic_increasing

    monkeypatch.setattr(tracking, "ARTIFACT_ROOT", tmp_path / "artifacts")
    results = train(algorithms=["LogisticRegression"], folds=2, data_folder=tmp_path / "raw",
                    tracking_uri=f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}")
    scores = {result["feature_set"]: result["test_roc_auc"] for result in results}
    assert scores["engineered"] > scores["basic"] and scores["engineered"] > 0.65
    version, _ = tracking.champion(MODEL_NAME)
    assert int(version.version) == 1
