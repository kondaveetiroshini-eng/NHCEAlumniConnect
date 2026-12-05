from alumni_connect import assistant, matching
from alumni_connect.extensions import db
from alumni_connect.models import Department, Notification, Question


def chat(client, text):
    assistant._hits.clear()
    return client.post("/assistant/chat", json={"messages": [{"role": "user", "content": text}]}).get_json()["reply"]


def test_similarity_rewards_shared_skills_and_department(make_user):
    cse = Department(name="CSE")
    db.session.add(cse)
    db.session.commit()
    student = make_user("student", skills="Python, SQL, Machine Learning", department_id=cse.id).profile
    close = make_user("alumni", skills="python, sql, Spark", department_id=cse.id, open_to_mentoring=True).profile
    far = make_user("alumni", skills="AutoCAD, SolidWorks").profile
    near_result = matching.similarity(student, close)
    assert near_result["score"] > matching.similarity(student, far)["score"]
    assert near_result["shared_skills"] == ["python", "sql"]
    assert "same department" in near_result["reasons"]


def test_student_gets_ranked_similar_alumni_through_buddy(client, make_user, login):
    make_user("alumni", full_name="Data Person", skills="Python, SQL, Machine Learning", job_title="Data Scientist")
    make_user("alumni", full_name="Mech Person", skills="AutoCAD")
    make_user("alumni", approved=False, full_name="Hidden Match", skills="Python, SQL, Machine Learning")
    login(make_user("student", skills="Python, Machine Learning"))
    reply = chat(client, "Match me with similar alumni")
    assert reply.index("Data Person") >= 0 and "Hidden Match" not in reply and "Mech Person" not in reply
    assert "% similar" in reply and "shared skills" in reply


def test_student_without_skills_is_told_to_add_them(client, make_user, login):
    login(make_user("student", skills=""))
    assert "Add your skills" in chat(client, "match me")


def test_alumni_get_questions_that_fit_their_skills(client, make_user, login):
    asker = make_user("student")
    db.session.add_all([Question(author_id=asker.id, title="How to learn Python for data roles?", body="Tips?",
                                 topic="Careers"),
                        Question(author_id=asker.id, title="Best welding course?", body="Mechanical", topic="Other")])
    db.session.commit()
    login(make_user("alumni", skills="Python, Data Science", job_title="Data Engineer"))
    reply = chat(client, "Questions that match my skills")
    assert "How to learn Python" in reply and "welding" not in reply


def test_casual_misspelt_match_request_is_understood(client, make_user, login):
    make_user("alumni", full_name="Data Person", skills="Python, SQL")
    login(make_user("student", skills="Python"))
    assert "Data Person" in chat(client, "can u get me good alumin profile to match mine")
    assert "Data Person" in chat(client, "suggest some alumini for me")


def test_alumni_asking_for_matches_get_similar_alumni(client, make_user, login):
    make_user("alumni", full_name="Peer Engineer", skills="Python, SQL")
    login(make_user("alumni", full_name="Me Myself", skills="Python, SQL"))
    reply = chat(client, "can u get me good alumin profile to match mine")
    assert "Peer Engineer" in reply and "Me Myself" not in reply and "Alumni with profiles most like yours" in reply


def test_approving_alumnus_notifies_similar_students(client, make_user, login):
    similar = make_user("student", skills="Python, SQL, Machine Learning")
    unrelated = make_user("student", skills="AutoCAD")
    alumnus = make_user("alumni", approved=False, full_name="New Mentor", skills="Python, SQL, Machine Learning")
    login(make_user("admin"))
    client.post(f"/admin/members/{alumnus.id}/approve")
    matches = db.session.scalars(db.select(Notification).filter_by(kind="match")).all()
    assert [item.user_id for item in matches] == [similar.id]
    assert "New Mentor" in matches[0].text and unrelated.id not in [item.user_id for item in matches]


def test_approving_student_sends_their_top_matches(client, make_user, login):
    make_user("alumni", full_name="Asha Rao", skills="Python, SQL")
    student = make_user("student", approved=False, skills="Python, SQL")
    login(make_user("admin"))
    client.post(f"/admin/members/{student.id}/approve")
    item = db.session.scalar(db.select(Notification).filter_by(user_id=student.id, kind="match"))
    assert "Asha Rao" in item.text
