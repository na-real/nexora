"""Database models package for NEXORA."""

from datetime import datetime, timezone

from app.extensions import db


def utcnow() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class TimestampMixin:
    """Shared created_at and updated_at UTC timestamps."""

    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


from app.models.user import (  # noqa: E402
    AdditionalItem,
    Certification,
    Education,
    Experience,
    PasswordResetToken,
    Project,
    Skill,
    User,
    UserProfile,
)
from app.models.resume import Resume, ResumeSection, ResumeVersion  # noqa: E402
from app.models.job import JobAnalysis, JobDescription  # noqa: E402
from app.models.tailoring import (  # noqa: E402
    SuggestionApproval,
    TailoringSession,
    TailoringSuggestion,
)
from app.models.career import (  # noqa: E402
    ATSAnalysis,
    CoverLetter,
    JobApplication,
    LearningProgress,
    SkillGap,
)

__all__ = [
    "TimestampMixin",
    "utcnow",
    "User",
    "PasswordResetToken",
    "UserProfile",
    "Education",
    "Experience",
    "Project",
    "Skill",
    "Certification",
    "AdditionalItem",
    "Resume",
    "ResumeSection",
    "ResumeVersion",
    "JobDescription",
    "JobAnalysis",
    "TailoringSession",
    "TailoringSuggestion",
    "SuggestionApproval",
    "CoverLetter",
    "ATSAnalysis",
    "SkillGap",
    "LearningProgress",
    "JobApplication",
]
