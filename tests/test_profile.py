import pytest

from alumni_connect.extensions import db
from alumni_connect.models import Department


@pytest.mark.parametrize("link", ["http://www.linkedin.com/in/x", "https://evil.example/in/x",
                                  "https://www.linkedin.com/company/x", "javascript:alert(1)"])
def test_invalid_linkedin_links_rejected(client, make_user, login, link):
    alumni = make_user("alumni")
    login(alumni)
    response = client.post("/profile", data={"full_name": "Alumni", "department_id": "0", "linkedin_url": link})
    assert response.status_code == 200 and b"Use a LinkedIn profile link" in response.data
    assert alumni.profile.linkedin_url == ""


def test_alumni_saves_profile(client, make_user, login):
    department = Department(name="Computer Science and Engineering")
    db.session.add(department)
    db.session.commit()
    alumni = make_user("alumni")
    login(alumni)
    client.post("/profile", data={"full_name": "Updated Name", "department_id": str(department.id),
                                  "graduation_year": "2018", "company": "Sample Co", "job_title": "Engineer",
                                  "skills": "Python", "bio": "Hello",
                                  "linkedin_url": "https://www.linkedin.com/in/updated", "show_linkedin": "y",
                                  "open_to_mentoring": "y"})
    profile = alumni.profile
    assert profile.full_name == "Updated Name" and profile.department_id == department.id
    assert profile.linkedin_url == "https://www.linkedin.com/in/updated" and profile.open_to_mentoring
    assert profile.show_linkedin


def test_student_profile_has_no_alumni_fields(client, make_user, login):
    login(make_user("student"))
    page = client.get("/profile").data
    assert b"Expected graduation year" in page
    assert b"linkedin_url" not in page and b"show_linkedin" not in page and b"job_title" not in page


def test_admin_has_no_member_profile(client, make_user, login):
    login(make_user("admin"))
    assert client.get("/profile").status_code == 404
