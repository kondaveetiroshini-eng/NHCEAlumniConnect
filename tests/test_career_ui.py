import pytest

from alumni_connect import career
from alumni_connect.extensions import db
from alumni_connect.models import Connection, Department

CAREER = {"model_version": "2", "target_role": "Data Engineer",
          "predictions": [{"role": "Data Engineer", "probability": 0.82},
                          {"role": "Data Scientist", "probability": 0.06},
                          {"role": "Backend Developer", "probability": 0.05}],
          "skill_gaps": [{"skill": "data warehousing", "new_probability": 0.93, "gain": 0.11}]}


@pytest.fixture
def fake_service(monkeypatch):
    calls = []

    def respond(path, payload):
        calls.append((path, payload))
        if path == "/career-path":
            return CAREER
        if path == "/mentors":
            ids = [item["alumni_id"] for item in payload["candidates"]]
            if payload.get("role") is None:
                return {"model_version": "1", "mentors": [
                    {"alumni_id": alumni_id, "role": None, "match_probability": 0.6, "reasons": []}
                    for alumni_id in ids]}
            return {"model_version": "1", "mentors": [
                {"alumni_id": ids[0], "role": "Data Engineer", "match_probability": 0.91,
                 "reasons": ["Same department", "2 shared skills: python, sql"]}]}
        return {"model_version": "1", "alumni_id": payload["alumnus"]["alumni_id"], "role": None,
                "match_probability": 0.35, "reasons": ["Different department", "No shared skills"]}
    monkeypatch.setattr(career, "call_service", respond)
    return calls


@pytest.fixture
def student(make_user):
    department = Department(name="Computer Science and Engineering")
    db.session.add(department)
    db.session.commit()
    return make_user("student", skills="Python, SQL, Spark", department_id=department.id, cgpa=8.1)


def test_profile_shows_career_path_and_skill_gap(client, login, student, fake_service):
    login(student)
    page = client.get("/profile").get_data(as_text=True)
    assert "Your career path" in page and "Data Engineer" in page and "82%" in page
    assert "data warehousing" in page and "82% &rarr; 93%" in page
    assert "/alumni-directory/?role=Data+Engineer" in page
    sent = fake_service[0][1]
    assert sent["skills"] == "Python, SQL, Spark" and sent["department"] == "Computer Science and Engineering"
    assert sent["cgpa"] == 8.1 and sent["user_id"] == student.id


def test_student_saves_career_fields_and_blank_counts_become_zero(client, login, student, fake_service):
    login(student)
    client.post("/profile", data={"full_name": "Student", "department_id": "0", "skills": "Java",
                                  "cgpa": "7.5", "internships": "2", "projects": "", "certifications": ""})
    profile = db.session.get(type(student.profile), student.profile.id)
    assert (profile.cgpa, profile.internships, profile.projects, profile.certifications) == (7.5, 2, 0, 0)


def test_career_fields_are_validated(client, login, student, fake_service):
    login(student)
    response = client.post("/profile", data={"full_name": "Student", "department_id": "0", "cgpa": "11"})
    assert "Number must be between 0 and 10" in response.get_data(as_text=True)


def test_alumni_profile_has_no_career_fields_or_card(client, login, make_user, fake_service):
    alumni = make_user("alumni")
    login(alumni)
    page = client.get("/profile").get_data(as_text=True)
    assert "cgpa" not in page and "Your career path" not in page and not fake_service


def test_preview_scores_unsaved_values(client, login, student, fake_service):
    login(student)
    response = client.post("/profile/career-preview", data={"full_name": "Student", "department_id": "0",
                                                            "skills": "Kubernetes, Docker"})
    assert response.status_code == 200 and "Data Engineer" in response.get_data(as_text=True)
    assert fake_service[-1][1]["skills"] == "Kubernetes, Docker"
    assert student.profile.skills == "Python, SQL, Spark"


def test_preview_is_for_students_only(client, login, make_user, fake_service):
    login(make_user("alumni"))
    assert client.post("/profile/career-preview", data={}).status_code == 404


def test_service_down_keeps_pages_working(client, login, student, monkeypatch):
    monkeypatch.setattr(career, "call_service", lambda path, payload: None)
    login(student)
    assert "temporarily unavailable" in client.get("/profile").get_data(as_text=True)
    assert "temporarily unavailable" in client.get("/alumni-directory/").get_data(as_text=True)


def test_find_alumni_recommends_mentors_with_history(client, login, student, make_user, fake_service):
    mentor = make_user("alumni", full_name="Priya Sample", job_title="Data Engineer", open_to_mentoring=True)
    other_student = make_user("student")
    db.session.add(Connection(student_id=other_student.id, alumni_id=mentor.id, note="Hi",
                              status="accepted", responded_at=db.func.now()))
    db.session.commit()
    login(student)
    page = client.get("/alumni-directory/").get_data(as_text=True)
    assert "Recommended mentors for Data Engineer" in page and "91% &middot; Strong match" in page
    sent = fake_service[-1][1]
    assert sent["role"] == "Data Engineer"
    assert sent["candidates"][0]["prior_accepted"] == 1


def test_searching_hides_recommendations_but_keeps_match_percent(client, login, student, make_user, fake_service):
    make_user("alumni", job_title="Data Engineer")
    login(student)
    page = client.get("/alumni-directory/?q=data").get_data(as_text=True)
    assert "Recommended mentors" not in page and "60% match" in page
    assert [path for path, _ in fake_service] == ["/mentors"]


def test_every_listed_alumnus_shows_match_percent(client, login, student, make_user, fake_service):
    make_user("alumni", full_name="Asha Sample", open_to_mentoring=True)
    make_user("alumni", full_name="Rahul Sample")
    login(student)
    main_list = client.get("/alumni-directory/").get_data(as_text=True).split('aria-label="Alumni"')[1]
    assert main_list.count("60% match") == 2


def test_alumni_profile_shows_match_before_and_after_connecting(client, login, student, make_user, fake_service):
    mentor = make_user("alumni", full_name="Rahul Sample")
    login(student)
    page = client.get(f"/alumni-directory/{mentor.id}").get_data(as_text=True)
    assert "Mentor match: 35% &middot; Low match" in page and "Different department" in page
    assert "Tip: mention a shared interest" in page
    db.session.add(Connection(student_id=student.id, alumni_id=mentor.id, note="Hi"))
    db.session.commit()
    page = client.get(f"/alumni-directory/{mentor.id}").get_data(as_text=True)
    assert "Mentor match: 35%" in page and "Tip: mention" not in page and "Waiting for" in page


def test_call_service_is_off_without_url(app):
    with app.test_request_context():
        assert career.call_service("/career-path", {}) is None


@pytest.mark.parametrize("probability, css", [(0.85, "match-strong"), (0.7, "match-strong"), (0.69, "match-moderate"),
                                              (0.5, "match-moderate"), (0.49, "match-low"), (0.1, "match-low")])
def test_match_colours_green_amber_red(probability, css):
    assert career.match_level(probability)[1] == css
