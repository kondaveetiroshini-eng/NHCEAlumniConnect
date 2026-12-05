from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from alumni_connect.extensions import db

ROLES = ("admin", "alumni", "student")
TOPICS = ("Careers", "Higher studies", "Internships", "Placements", "Projects", "Other")


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False)
    is_approved = db.Column(db.Boolean, nullable=False, default=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    is_sample = db.Column(db.Boolean, nullable=False, default=False)
    # New sign-ups start unverified (set in auth.register); admin-made and older accounts count as verified.
    email_verified = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    profile = db.relationship("Profile", uselist=False, back_populates="user", cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def name(self):
        return self.profile.full_name if self.profile else self.email


class PasswordResetCode(db.Model):
    __tablename__ = "password_reset_codes"
    __table_args__ = (db.UniqueConstraint("user_id"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    code_hash = db.Column(db.String(64), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    attempts = db.Column(db.Integer, nullable=False, default=0, server_default="0")


class Department(db.Model):
    __tablename__ = "departments"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)


class Profile(db.Model):
    __tablename__ = "profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True)
    full_name = db.Column(db.String(120), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id"))
    graduation_year = db.Column(db.Integer)
    company = db.Column(db.String(120), nullable=False, default="")
    job_title = db.Column(db.String(120), nullable=False, default="")
    skills = db.Column(db.String(300), nullable=False, default="")
    bio = db.Column(db.Text, nullable=False, default="")
    linkedin_url = db.Column(db.String(300), nullable=False, default="")
    show_linkedin = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    open_to_mentoring = db.Column(db.Boolean, nullable=False, default=False)
    # Inputs for the career-path model.
    cgpa = db.Column(db.Float)
    internships = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    projects = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    certifications = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    # File name in instance/uploads/avatars (random, re-encoded JPEG); empty = show initials.
    photo = db.Column(db.String(64), nullable=False, default="", server_default="")
    user = db.relationship("User", back_populates="profile")
    department = db.relationship("Department")

    @property
    def linkedin_for_students(self):
        """The link is shown only when the alumni has added it and chosen to share it."""
        return self.linkedin_url if self.show_linkedin and self.linkedin_url else ""


class Question(db.Model):
    __tablename__ = "questions"
    id = db.Column(db.Integer, primary_key=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    body = db.Column(db.Text, nullable=False)
    topic = db.Column(db.String(30), nullable=False)
    is_hidden = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    author = db.relationship("User")
    answers = db.relationship("Answer", back_populates="question",
                              order_by=lambda: (Answer.created_at, Answer.id))

    def visible_answers(self, include_hidden=False):
        return [answer for answer in self.answers if include_hidden or not answer.is_hidden]


class Answer(db.Model):
    __tablename__ = "answers"
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False, index=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    is_hidden = db.Column(db.Boolean, nullable=False, default=False)
    # The asking student marks at most one alumni reply as the answer that helped.
    is_accepted = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    question = db.relationship("Question", back_populates="answers")
    author = db.relationship("User")
    votes = db.relationship("AnswerVote", cascade="all, delete-orphan")


class AnswerVote(db.Model):
    __tablename__ = "answer_votes"
    __table_args__ = (db.UniqueConstraint("answer_id", "user_id"),)
    id = db.Column(db.Integer, primary_key=True)
    answer_id = db.Column(db.Integer, db.ForeignKey("answers.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


JOB_KINDS = ("Job", "Internship")


class Job(db.Model):
    """A job or internship posted by an alumnus or the admin."""
    __tablename__ = "jobs"
    id = db.Column(db.Integer, primary_key=True)
    poster_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    company = db.Column(db.String(120), nullable=False)
    kind = db.Column(db.String(20), nullable=False, default="Job")
    location = db.Column(db.String(120), nullable=False, default="")
    skills = db.Column(db.String(300), nullable=False, default="")
    description = db.Column(db.Text, nullable=False)
    apply_url = db.Column(db.String(300), nullable=False, default="")
    deadline = db.Column(db.Date)
    is_open = db.Column(db.Boolean, nullable=False, default=True)
    is_hidden = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    poster = db.relationship("User")


class Event(db.Model):
    """A talk, webinar or meet-up hosted by an alumnus or the admin. Times are stored in UTC."""
    __tablename__ = "events"
    id = db.Column(db.Integer, primary_key=True)
    host_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    starts_at = db.Column(db.DateTime, nullable=False, index=True)
    location = db.Column(db.String(200), nullable=False, default="")
    join_url = db.Column(db.String(300), nullable=False, default="")
    capacity = db.Column(db.Integer)
    is_cancelled = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    host = db.relationship("User")
    rsvps = db.relationship("EventRSVP", back_populates="event", cascade="all, delete-orphan")


class EventRSVP(db.Model):
    __tablename__ = "event_rsvps"
    __table_args__ = (db.UniqueConstraint("event_id", "user_id"),)
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    event = db.relationship("Event", back_populates="rsvps")
    user = db.relationship("User")


CONNECTION_STATUSES = ("pending", "accepted", "declined")


class Connection(db.Model):
    """A student's request to talk privately with one alumni."""
    __tablename__ = "connections"
    __table_args__ = (db.UniqueConstraint("student_id", "alumni_id"),)
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    alumni_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    note = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(10), nullable=False, default="pending")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    responded_at = db.Column(db.DateTime)
    student = db.relationship("User", foreign_keys=[student_id])
    alumni = db.relationship("User", foreign_keys=[alumni_id])
    messages = db.relationship("Message", back_populates="connection",
                               order_by=lambda: (Message.created_at, Message.id))

    def includes(self, user):
        return user.id in (self.student_id, self.alumni_id)

    def other_person(self, user):
        return self.alumni if user.id == self.student_id else self.student


class Message(db.Model):
    __tablename__ = "messages"
    id = db.Column(db.Integer, primary_key=True)
    connection_id = db.Column(db.Integer, db.ForeignKey("connections.id"), nullable=False, index=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    connection = db.relationship("Connection", back_populates="messages")
    sender = db.relationship("User")


class Notification(db.Model):
    """Something a member should know about: a reply, a request, an approval."""
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = db.Column(db.String(30), nullable=False)
    text = db.Column(db.String(300), nullable=False)
    link = db.Column(db.String(300), nullable=False, default="")
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)


class MentorSlot(db.Model):
    """A mentoring time an alumnus offers; one student can book it. Times are stored in UTC."""
    __tablename__ = "mentor_slots"
    id = db.Column(db.Integer, primary_key=True)
    alumni_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    starts_at = db.Column(db.DateTime, nullable=False, index=True)
    duration_minutes = db.Column(db.Integer, nullable=False, default=30)
    place = db.Column(db.String(200), nullable=False, default="")
    meet_url = db.Column(db.String(300), nullable=False, default="")
    status = db.Column(db.String(10), nullable=False, default="open")  # open, booked, cancelled
    student_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), index=True)
    topic = db.Column(db.String(300), nullable=False, default="")
    booked_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    alumni = db.relationship("User", foreign_keys=[alumni_id])
    student = db.relationship("User", foreign_keys=[student_id])


class PredictionLog(db.Model):
    """One prediction served by the ML service, kept for drift monitoring."""
    __tablename__ = "prediction_log"
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    model_name = db.Column(db.String(40), nullable=False, index=True)
    model_version = db.Column(db.String(20), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    features = db.Column(db.JSON, nullable=False)
    output = db.Column(db.JSON, nullable=False)
