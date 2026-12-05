import csv
from datetime import date

import pytest

from alumni_connect.extensions import db
from alumni_connect.models import PredictionLog
from ml.catalog import GENAI_SKILLS, ROLE_TITLES, SKILL_ALIASES, TITLE_TO_ROLE
from ml.synth import generate


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    folder = tmp_path_factory.mktemp("raw")
    return folder, generate(seed=7, drift=True, out_dir=folder)


def read(folder, name):
    with (folder / name).open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def acceptance(rows):
    answered = [row for row in rows if row["status"] != "pending"]
    return sum(row["status"] == "accepted" for row in answered) / len(answered)


def test_same_seed_gives_identical_files(data, tmp_path):
    folder, _ = data
    generate(seed=7, drift=True, out_dir=tmp_path)
    for name in ("alumni.csv", "connections.csv", "students_drift.csv"):
        assert (tmp_path / name).read_bytes() == (folder / name).read_bytes()


def test_files_have_expected_sizes_and_no_hidden_columns(data):
    folder, _ = data
    assert len(read(folder, "alumni.csv")) == 2000
    assert len(read(folder, "students.csv")) == 500
    connections = read(folder, "connections.csv")
    assert len(connections) == 3000
    assert not any(column.startswith("_") for column in connections[0])


def test_connections_are_unique_and_consistent(data):
    folder, _ = data
    rows = read(folder, "connections.csv") + read(folder, "connections_drift.csv")
    assert len({(row["student_id"], row["alumni_id"]) for row in rows}) == len(rows)
    for row in rows:
        assert row["status"] in ("accepted", "declined", "pending")
        assert bool(row["responded_at"]) == (row["status"] != "pending")


def test_hidden_patterns_are_learnable(data):
    folder, _ = data
    mentoring = {row["alumni_id"]: row["open_to_mentoring"] == "1" for row in read(folder, "alumni.csv")}
    connections = read(folder, "connections.csv")
    open_rate = acceptance([row for row in connections if mentoring[row["alumni_id"]]])
    closed_rate = acceptance([row for row in connections if not mentoring[row["alumni_id"]]])
    assert open_rate > closed_rate + 0.15


def test_job_titles_map_back_to_roles(data):
    folder, _ = data
    for row in read(folder, "alumni.csv"):
        assert TITLE_TO_ROLE[row["job_title"].lower()] in ROLE_TITLES


def test_raw_data_contains_problems_for_preprocessing(data):
    folder, _ = data
    alumni = read(folder, "alumni.csv")
    assert any(row["skills"] == "" for row in alumni)
    assert any(row["cgpa"] == "" for row in alumni)
    assert any(int(row["graduation_year"]) > date.today().year + 2 for row in alumni)
    written = {skill.strip().lower() for row in alumni for skill in row["skills"].split(",")}
    assert written & set(SKILL_ALIASES)


def test_drift_batch_shifts_behaviour(data):
    folder, _ = data
    assert acceptance(read(folder, "connections_drift.csv")) < acceptance(read(folder, "connections.csv")) - 0.1

    def genai_share(rows):
        return sum(any(skill in row["skills"].lower() for skill in GENAI_SKILLS) for row in rows) / len(rows)
    assert genai_share(read(folder, "students_drift.csv")) > genai_share(read(folder, "students.csv")) + 0.2


def test_prediction_log_stores_json(app, make_user):
    student = make_user("student")
    db.session.add(PredictionLog(model_name="career-path", model_version="1", user_id=student.id,
                                 features={"skills": ["python"]}, output={"Data Engineer": 0.62}))
    db.session.commit()
    saved = db.session.scalar(db.select(PredictionLog))
    assert saved.output["Data Engineer"] == 0.62
    assert student.profile.internships == 0 and student.profile.cgpa is None
