"""JobDescription and JobAnalysis models."""

from __future__ import annotations

from app.extensions import db
from app.models import TimestampMixin


class JobDescription(TimestampMixin, db.Model):
    """User-submitted or uploaded target job description."""

    __tablename__ = "job_descriptions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    company = db.Column(db.String(200), nullable=False, default="")
    location = db.Column(db.String(150), nullable=False, default="")
    raw_text = db.Column(db.Text, nullable=False)
    source_type = db.Column(db.String(20), nullable=False, default="paste")  # paste | pdf | docx | txt
    original_filename = db.Column(db.String(255), nullable=True)

    user = db.relationship("User", back_populates="job_descriptions")
    analysis = db.relationship("JobAnalysis", back_populates="job_description", uselist=False, cascade="all, delete-orphan")


class JobAnalysis(TimestampMixin, db.Model):
    """Structured extraction and classification of a job description (editable by user)."""

    __tablename__ = "job_analyses"

    id = db.Column(db.Integer, primary_key=True)
    job_description_id = db.Column(
        db.Integer,
        db.ForeignKey("job_descriptions.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    extracted_title = db.Column(db.String(200), nullable=False, default="")
    extracted_company = db.Column(db.String(200), nullable=False, default="")
    required_skills = db.Column(db.JSON, nullable=False, default=list)
    preferred_skills = db.Column(db.JSON, nullable=False, default=list)
    technical_skills = db.Column(db.JSON, nullable=False, default=list)
    soft_skills = db.Column(db.JSON, nullable=False, default=list)
    responsibilities = db.Column(db.JSON, nullable=False, default=list)
    required_experience = db.Column(db.String(300), nullable=False, default="")
    education_requirements = db.Column(db.String(300), nullable=False, default="")
    tools_technologies = db.Column(db.JSON, nullable=False, default=list)
    certifications = db.Column(db.JSON, nullable=False, default=list)
    important_keywords = db.Column(db.JSON, nullable=False, default=list)
    is_demo_mode = db.Column(db.Boolean, default=False, nullable=False)
    user_edited = db.Column(db.Boolean, default=False, nullable=False)

    job_description = db.relationship("JobDescription", back_populates="analysis")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "job_description_id": self.job_description_id,
            "extracted_title": self.extracted_title,
            "extracted_company": self.extracted_company,
            "required_skills": self.required_skills or [],
            "preferred_skills": self.preferred_skills or [],
            "technical_skills": self.technical_skills or [],
            "soft_skills": self.soft_skills or [],
            "responsibilities": self.responsibilities or [],
            "required_experience": self.required_experience,
            "education_requirements": self.education_requirements,
            "tools_technologies": self.tools_technologies or [],
            "certifications": self.certifications or [],
            "important_keywords": self.important_keywords or [],
            "is_demo_mode": self.is_demo_mode,
            "user_edited": self.user_edited,
        }
