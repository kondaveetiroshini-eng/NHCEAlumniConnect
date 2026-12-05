from urllib.parse import urlsplit

from email_validator import EmailNotValidError, validate_email
from flask_wtf import FlaskForm
from wtforms import (BooleanField, DateField, DateTimeLocalField, FloatField, IntegerField, PasswordField,
                     SelectField, StringField, SubmitField, TextAreaField)
from wtforms.validators import EqualTo, InputRequired, Length, NumberRange, Optional, Regexp, ValidationError

from alumni_connect.models import JOB_KINDS, TOPICS


def normalize_email(value):
    try:
        return validate_email(value or "", check_deliverability=False).normalized.lower()
    except EmailNotValidError:
        raise ValidationError("Enter a valid email address.") from None


def check_linkedin(form, field):
    """Accept only https://linkedin.com/in/... profile links; the app never fetches them."""
    value = (field.data or "").strip()
    field.data = value
    if not value:
        return
    parts = urlsplit(value)
    host = (parts.hostname or "").lower()
    if (parts.scheme != "https" or parts.username or parts.password
            or not (host == "linkedin.com" or host.endswith(".linkedin.com"))
            or not parts.path.startswith("/in/") or len(parts.path) <= 4):
        raise ValidationError("Use a LinkedIn profile link such as https://www.linkedin.com/in/your-name")


def check_https_url(form, field):
    """Optional link that must be a plain https:// address (shown to members as a link)."""
    value = (field.data or "").strip()
    field.data = value
    if not value:
        return
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ValidationError("Use a full https:// link, for example https://careers.example.com/job/123")


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[InputRequired(), Length(max=254)])
    password = PasswordField("Password", validators=[InputRequired(), Length(max=128)])
    submit = SubmitField("Sign in")

    def validate_email(self, field):
        field.data = normalize_email(field.data)


class RegisterForm(FlaskForm):
    full_name = StringField("Full name", validators=[InputRequired(), Length(max=120)])
    email = StringField("Email", validators=[InputRequired(), Length(max=254)])
    password = PasswordField("Password", validators=[InputRequired(), Length(min=8, max=128)],
                             description="At least 8 characters.")
    confirm_password = PasswordField("Confirm password", validators=[
        InputRequired(), EqualTo("password", message="Passwords must match.")])
    submit = SubmitField("Create account")

    def validate_email(self, field):
        field.data = normalize_email(field.data)


class EmailForm(FlaskForm):
    email = StringField("Email", validators=[InputRequired(), Length(max=254)])
    submit = SubmitField("Send link")

    def validate_email(self, field):
        field.data = normalize_email(field.data)


class ForgotPasswordForm(EmailForm):
    submit = SubmitField("Send code")


class ResetPasswordCodeForm(FlaskForm):
    email = StringField("Email", validators=[InputRequired(), Length(max=254)])
    code = StringField("Verification code", validators=[
        InputRequired(), Length(min=6, max=6), Regexp(r"^[0-9]{6}$", message="Enter the 6-digit code.")])
    password = PasswordField("New password", validators=[InputRequired(), Length(min=8, max=128)],
                             description="At least 8 characters.")
    confirm_password = PasswordField("Confirm new password", validators=[
        InputRequired(), EqualTo("password", message="Passwords must match.")])
    submit = SubmitField("Verify code and set password")

    def validate_email(self, field):
        field.data = normalize_email(field.data)


class ResetPasswordForm(FlaskForm):
    password = PasswordField("New password", validators=[InputRequired(), Length(min=8, max=128)],
                             description="At least 8 characters.")
    confirm_password = PasswordField("Confirm new password", validators=[
        InputRequired(), EqualTo("password", message="Passwords must match.")])
    submit = SubmitField("Set new password")


class ProfileForm(FlaskForm):
    full_name = StringField("Full name", validators=[InputRequired(), Length(max=120)])
    department_id = SelectField("Department", coerce=int, choices=[])
    graduation_year = IntegerField("Graduation year", validators=[Optional(), NumberRange(1990, 2040)])
    company = StringField("Company", validators=[Length(max=120)])
    job_title = StringField("Job title", validators=[Length(max=120)])
    skills = StringField("Skills", validators=[Length(max=300)],
                         description="Separate with commas, for example: Python, Data Science")
    bio = TextAreaField("About me", validators=[Length(max=2000)])
    linkedin_url = StringField("LinkedIn profile link", validators=[Length(max=300), check_linkedin],
                               description="Optional. Example: https://www.linkedin.com/in/your-name")
    show_linkedin = BooleanField("Let students connect with me on LinkedIn",
                                 description="When unticked, students do not see your LinkedIn link.")
    open_to_mentoring = BooleanField("Open to mentoring students")
    cgpa = FloatField("CGPA", validators=[Optional(), NumberRange(0, 10)], description="Out of 10. Optional.")
    internships = IntegerField("Internships completed", default=0, validators=[Optional(), NumberRange(0, 20)])
    projects = IntegerField("Projects completed", default=0, validators=[Optional(), NumberRange(0, 20)])
    certifications = IntegerField("Certifications", default=0, validators=[Optional(), NumberRange(0, 20)])
    submit = SubmitField("Save profile")


class QuestionForm(FlaskForm):
    title = StringField("Question", validators=[InputRequired(), Length(max=160)])
    topic = SelectField("Topic", choices=[(topic, topic) for topic in TOPICS])
    body = TextAreaField("Details", validators=[InputRequired(), Length(max=5000)])
    submit = SubmitField("Post question")


class AnswerForm(FlaskForm):
    body = TextAreaField("Your reply", validators=[InputRequired(), Length(max=5000)])
    submit = SubmitField("Post reply")


class DepartmentForm(FlaskForm):
    name = StringField("Department name", validators=[InputRequired(), Length(max=120)])
    submit = SubmitField("Add department")


class JobForm(FlaskForm):
    title = StringField("Role title", validators=[InputRequired(), Length(max=160)])
    company = StringField("Company", validators=[InputRequired(), Length(max=120)])
    kind = SelectField("Type", choices=[(kind, kind) for kind in JOB_KINDS])
    location = StringField("Location", validators=[Length(max=120)], description="City, or Remote.")
    skills = StringField("Skills wanted", validators=[Length(max=300)],
                         description="Separate with commas. Students with these skills are notified.")
    description = TextAreaField("Description", validators=[InputRequired(), Length(max=5000)])
    apply_url = StringField("Application link", validators=[Length(max=300), check_https_url],
                            description="Optional https:// link. Without one, students contact you through the site.")
    deadline = DateField("Apply by", validators=[Optional()])
    is_open = BooleanField("Open for applications", default=True)
    submit = SubmitField("Save job")


class EventForm(FlaskForm):
    title = StringField("Event title", validators=[InputRequired(), Length(max=160)])
    starts_at = DateTimeLocalField("Starts at (India time)", format="%Y-%m-%dT%H:%M", validators=[InputRequired()])
    location = StringField("Venue", validators=[Length(max=200)], description="Room or address; leave empty if online.")
    join_url = StringField("Online link", validators=[Length(max=300), check_https_url],
                           description="Optional https:// meeting link, shown only to people who RSVP.")
    capacity = IntegerField("Seats", validators=[Optional(), NumberRange(1, 5000)], description="Leave empty for no limit.")
    description = TextAreaField("Description", validators=[InputRequired(), Length(max=5000)])
    submit = SubmitField("Save event")


class ConnectForm(FlaskForm):
    note = TextAreaField("Introduce yourself", validators=[InputRequired(), Length(max=500)],
                         description="Say who you are and what you would like help with (up to 500 characters).")
    submit = SubmitField("Send connection request")


class MessageForm(FlaskForm):
    body = TextAreaField("Message", validators=[InputRequired(), Length(max=2000)])
    submit = SubmitField("Send")
