from datetime import timedelta
from io import BytesIO

import pytest
from PIL import Image

from alumni_connect.extensions import db
from alumni_connect.models import Job, MentorSlot, Notification, Question, utcnow


@pytest.fixture(autouse=True)
def uploads(app, tmp_path):
    app.config["UPLOAD_FOLDER"] = str(tmp_path)
    return tmp_path


def image_bytes(fmt="PNG", size=(800, 600), exif=False):
    buffer = BytesIO()
    image = Image.new("RGB", size, (120, 40, 200))
    if exif:
        data = Image.Exif()
        data[0x010F] = "SecretCamera"
        image.save(buffer, fmt, exif=data)
    else:
        image.save(buffer, fmt)
    return buffer.getvalue()


def upload(client, data, name="me.png"):
    return client.post("/profile/photo", data={"photo": (BytesIO(data), name)}, content_type="multipart/form-data")


# Photos

def test_photo_upload_is_resized_reencoded_and_served_to_members(client, make_user, login, uploads):
    user = make_user("alumni")
    login(user)
    upload(client, image_bytes("JPEG", exif=True), "me.jpg")
    db.session.refresh(user.profile)
    name = user.profile.photo
    assert name.endswith(".jpg")
    stored = Image.open(uploads / "avatars" / name)
    assert stored.size == (400, 400) and not stored.getexif()
    assert client.get(f"/avatars/{name}").status_code == 200
    client.post("/logout")
    assert client.get(f"/avatars/{name}").status_code == 302


def test_non_image_and_bad_names_rejected(client, make_user, login):
    user = make_user("student")
    login(user)
    response = upload(client, b"<script>alert(1)</script>", "evil.png")
    db.session.refresh(user.profile)
    assert user.profile.photo == "" and response.status_code == 302
    assert "readable image" in client.get("/profile").get_data(as_text=True)
    assert client.get("/avatars/..%2F..%2Fsecret.jpg").status_code == 404


def test_remove_photo_deletes_file(client, make_user, login, uploads):
    user = make_user("student")
    login(user)
    upload(client, image_bytes())
    db.session.refresh(user.profile)
    path = uploads / "avatars" / user.profile.photo
    assert path.exists()
    client.post("/profile/photo/remove")
    db.session.refresh(user.profile)
    assert user.profile.photo == "" and not path.exists()


# Mentoring sessions

def local_input(delta):
    """A datetime-local value in India time, delta from now."""
    return (utcnow() + timedelta(hours=5, minutes=30) + delta).strftime("%Y-%m-%dT%H:%M")


def test_alumni_offer_and_student_books_with_calendar_invite(client, app, make_user, login):
    alumnus = make_user("alumni", skills="Python")
    login(alumnus)
    client.post("/sessions/slots", data={"starts_at": local_input(timedelta(days=2)), "duration_minutes": "30",
                                         "place": "Online", "meet_url": "https://meet.example.com/a"})
    slot = db.session.scalar(db.select(MentorSlot))
    assert slot.status == "open"
    client.post("/logout")
    student = make_user("student", skills="Python")
    login(student)
    assert "Book" in client.get(f"/alumni-directory/{alumnus.id}").get_data(as_text=True)
    client.post(f"/sessions/{slot.id}/book", data={"topic": "Resume review"})
    db.session.refresh(slot)
    assert slot.status == "booked" and slot.student_id == student.id
    assert db.session.scalar(db.select(Notification).filter_by(user_id=alumnus.id, kind="session"))
    mails = app.extensions["sent_mail"][-2:]
    assert {mail["To"] for mail in mails} == {alumnus.email, student.email}
    invite = next(part for part in mails[0].iter_attachments())
    assert invite.get_content_type() == "text/calendar" and b"BEGIN:VEVENT" in invite.get_payload(decode=True)
    assert "https://meet.example.com/a" in client.get("/sessions/").get_data(as_text=True)


def test_slot_cannot_be_double_booked_and_student_limit(client, make_user, login):
    alumnus = make_user("alumni")
    slots = [MentorSlot(alumni_id=alumnus.id, starts_at=utcnow() + timedelta(days=day)) for day in range(1, 6)]
    db.session.add_all(slots)
    db.session.commit()
    first = make_user("student")
    login(first)
    for slot in slots[:3]:
        client.post(f"/sessions/{slot.id}/book", data={"topic": "Hi"})
    client.post(f"/sessions/{slots[3].id}/book", data={"topic": "Hi"})
    assert db.session.get(MentorSlot, slots[3].id).status == "open"
    client.post("/logout")
    login(make_user("student"))
    client.post(f"/sessions/{slots[0].id}/book", data={"topic": "Mine?"})
    assert db.session.get(MentorSlot, slots[0].id).student_id == first.id


def test_student_cancel_reopens_slot_and_others_cannot_cancel(client, make_user, login):
    alumnus = make_user("alumni")
    student = make_user("student")
    slot = MentorSlot(alumni_id=alumnus.id, starts_at=utcnow() + timedelta(days=1), status="booked",
                      student_id=student.id, topic="x")
    db.session.add(slot)
    db.session.commit()
    login(make_user("student"))
    assert client.post(f"/sessions/{slot.id}/cancel").status_code == 403
    client.post("/logout")
    login(student)
    client.post(f"/sessions/{slot.id}/cancel")
    db.session.refresh(slot)
    assert slot.status == "open" and slot.student_id is None
    assert db.session.scalar(db.select(Notification).filter_by(user_id=alumnus.id, kind="session"))


def test_past_slot_rejected(client, make_user, login):
    login(make_user("alumni"))
    client.post("/sessions/slots", data={"starts_at": local_input(timedelta(hours=-2)), "duration_minutes": "30"})
    assert db.session.scalar(db.select(MentorSlot)) is None


# Feed

def test_feed_is_home_and_shows_activity_and_suggestions(client, make_user, login):
    alumnus = make_user("alumni", full_name="Asha Rao", skills="Python, SQL")
    asker = make_user("student")
    db.session.add_all([Question(author_id=asker.id, title="Visible question", body="x", topic="Careers"),
                        Question(author_id=asker.id, title="Hidden question", body="x", topic="Careers", is_hidden=True),
                        Job(poster_id=alumnus.id, title="Data intern", company="A", skills="Python", description="x")])
    db.session.commit()
    student = make_user("student", skills="Python")
    assert login(student).location.endswith("/feed/")
    page = client.get("/feed/").get_data(as_text=True)
    assert "Visible question" in page and "Hidden question" not in page
    assert "Data intern" in page and "Asha Rao" in page and "% similar" in page and "% fit" in page


def test_admin_feed_redirects_to_dashboard(client, make_user, login):
    login(make_user("admin"))
    assert client.get("/feed/").location.endswith("/admin/")
