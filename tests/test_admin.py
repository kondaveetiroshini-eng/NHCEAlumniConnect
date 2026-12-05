from alumni_connect.extensions import db
from alumni_connect.models import Department, User


def test_members_cannot_open_admin_pages(client, make_user, login):
    login(make_user("alumni"))
    for path in ("/admin/", "/admin/members", "/admin/departments"):
        assert client.get(path).status_code == 403


def test_approve_pending_member(client, make_user, login):
    pending = make_user("alumni", approved=False, full_name="Waiting Person")
    login(make_user("admin"))
    assert b"Waiting Person" in client.get("/admin/").data
    client.post(f"/admin/members/{pending.id}/approve")
    assert db.session.get(User, pending.id).is_approved


def test_reject_removes_pending_member_only(client, make_user, login):
    pending, approved = make_user("student", approved=False), make_user("student")
    login(make_user("admin"))
    client.post(f"/admin/members/{pending.id}/reject")
    assert db.session.get(User, pending.id) is None
    assert client.post(f"/admin/members/{approved.id}/reject").status_code == 400


def test_deactivated_member_cannot_sign_in(client, make_user, login):
    member = make_user("alumni")
    login(make_user("admin"))
    client.post(f"/admin/members/{member.id}/toggle-active")
    client.post("/logout")
    assert b"incorrect" in login(member).data


def test_admin_edits_alumni_record(client, make_user, login):
    member = make_user("alumni")
    login(make_user("admin"))
    client.post(f"/admin/members/{member.id}/edit", data={"full_name": "Corrected Name", "department_id": "0"})
    assert member.profile.full_name == "Corrected Name"


def test_admin_accounts_cannot_be_managed_as_members(client, make_user, login):
    other_admin = make_user("admin")
    login(make_user("admin"))
    assert client.post(f"/admin/members/{other_admin.id}/toggle-active").status_code == 404


def test_add_department_once(client, make_user, login):
    login(make_user("admin"))
    client.post("/admin/departments", data={"name": "Civil Engineering"})
    response = client.post("/admin/departments", data={"name": "Civil Engineering"})
    assert b"already exists" in response.data
    assert db.session.scalar(db.select(db.func.count(Department.id))) == 1
