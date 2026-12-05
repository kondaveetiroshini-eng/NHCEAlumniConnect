"""Request and response shapes for the ML service (validated by Pydantic, like DTOs with DataAnnotations)."""

from pydantic import BaseModel, Field, field_validator

Skills = list[str] | str


def join_skills(value):
    """Accept either ["Python", "SQL"] or "Python, SQL"."""
    if isinstance(value, list):
        if len(value) > 50:
            raise ValueError("at most 50 skills")
        return ", ".join(str(item)[:60] for item in value)
    return str(value)[:2000]


class StudentProfile(BaseModel):
    department: str = Field("", max_length=120)
    skills: Skills = ""
    graduation_year: int | None = Field(None, ge=1950, le=2100)
    cgpa: float | None = Field(None, ge=0, le=10)
    internships: int = Field(0, ge=0, le=20)
    projects: int = Field(0, ge=0, le=20)
    certifications: int = Field(0, ge=0, le=20)

    @field_validator("skills", mode="before")
    @classmethod
    def skills_as_text(cls, value):
        return join_skills(value)


class AlumniCandidate(BaseModel):
    alumni_id: int | str
    department: str = Field("", max_length=120)
    graduation_year: int | None = Field(None, ge=1950, le=2100)
    skills: Skills = ""
    job_title: str = Field("", max_length=120)
    open_to_mentoring: bool = False
    forum_answers: int = Field(0, ge=0, le=100_000)
    prior_answered: int = Field(0, ge=0, le=100_000, description="requests this alumnus has answered so far")
    prior_accepted: int = Field(0, ge=0, le=100_000)

    @field_validator("skills", mode="before")
    @classmethod
    def skills_as_text(cls, value):
        return join_skills(value)


class CareerRequest(StudentProfile):
    user_id: int | None = None
    target_role: str | None = Field(None, max_length=60, description="role to compute skill gaps for")


class RoleProbability(BaseModel):
    role: str
    probability: float


class SkillGap(BaseModel):
    skill: str
    new_probability: float
    gain: float


class CareerResponse(BaseModel):
    model_version: str
    predictions: list[RoleProbability]
    target_role: str
    skill_gaps: list[SkillGap]


class MentorsRequest(BaseModel):
    student: StudentProfile
    user_id: int | None = None
    role: str | None = Field(None, max_length=60, description="only alumni working in this role")
    note: str = Field("", max_length=500)
    candidates: list[AlumniCandidate] = Field(max_length=500)
    limit: int = Field(5, ge=1, le=20)


class MatchRequest(BaseModel):
    student: StudentProfile
    user_id: int | None = None
    alumnus: AlumniCandidate
    note: str = Field("", max_length=500)


class MentorMatch(BaseModel):
    alumni_id: int | str
    role: str | None
    match_probability: float
    reasons: list[str]


class MentorsResponse(BaseModel):
    model_version: str
    mentors: list[MentorMatch]


class MatchResponse(MentorMatch):
    model_version: str
