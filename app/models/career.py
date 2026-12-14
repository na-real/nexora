"""CoverLetter, ATSAnalysis, SkillGap, LearningProgress, and JobApplication models."""

from __future__ import annotations

from app.extensions import db
from app.models import TimestampMixin


class CoverLetter(TimestampMixin, db.Model):
    """AI-assisted, user-editable personalized cover letter."""

    __tablename__ = "cover_letters"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    job_description_id = db.Column(db.Integer, db.ForeignKey("job_descriptions.id", ondelete="SET NULL"), nullable=True)
    title = db.Column(db.String(200), nullable=False)
    company_name = db.Column(db.String(200), nullable=False, default="")
    job_title = db.Column(db.String(200), nullable=False, default="")
    tone = db.Column(db.String(40), nullable=False, default="professional")
    content = db.Column(db.Text, nullable=False)
    version_number = db.Column(db.Integer, default=1, nullable=False)
    is_demo_mode = db.Column(db.Boolean, default=False, nullable=False)

    user = db.relationship("User", back_populates="cover_letters")
    resume = db.relationship("Resume")
    job_description = db.relationship("JobDescription")


class ATSAnalysis(TimestampMixin, db.Model):
    """Estimated ATS compatibility analysis report."""

    __tablename__ = "ats_analyses"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True)
    job_description_id = db.Column(db.Integer, db.ForeignKey("job_descriptions.id", ondelete="SET NULL"), nullable=True)
    overall_score = db.Column(db.Integer, nullable=False)
    keyword_match_pct = db.Column(db.Float, nullable=False, default=0.0)
    skills_match_pct = db.Column(db.Float, nullable=False, default=0.0)
    readability_score = db.Column(db.Integer, nullable=False, default=0)
    structure_score = db.Column(db.Integer, nullable=False, default=0)
    matched_keywords = db.Column(db.JSON, nullable=False, default=list)
    missing_keywords = db.Column(db.JSON, nullable=False, default=list)
    formatting_warnings = db.Column(db.JSON, nullable=False, default=list)
    suggestions = db.Column(db.JSON, nullable=False, default=list)
    score_explanation = db.Column(db.Text, nullable=False, default="")
    ai_feedback = db.Column(db.Text, nullable=False, default="")
    is_demo_mode = db.Column(db.Boolean, default=False, nullable=False)

    user = db.relationship("User", back_populates="ats_analyses")
    resume = db.relationship("Resume")
    job_description = db.relationship("JobDescription")


class SkillGap(TimestampMixin, db.Model):
    """Skill gap report comparing user's verified skills to a job's requirements."""

    __tablename__ = "skill_gaps"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_description_id = db.Column(db.Integer, db.ForeignKey("job_descriptions.id", ondelete="CASCADE"), nullable=False, index=True)
    matched_skills = db.Column(db.JSON, nullable=False, default=list)
    existing_additional_skills = db.Column(db.JSON, nullable=False, default=list)
    missing_mandatory_skills = db.Column(db.JSON, nullable=False, default=list)
    missing_preferred_skills = db.Column(db.JSON, nullable=False, default=list)
    skills_requiring_confirmation = db.Column(db.JSON, nullable=False, default=list)
    learning_priorities = db.Column(db.JSON, nullable=False, default=list)
    is_demo_mode = db.Column(db.Boolean, default=False, nullable=False)

    user = db.relationship("User", back_populates="skill_gaps")
    job_description = db.relationship("JobDescription")


class LearningProgress(TimestampMixin, db.Model):
    """User's learning roadmap progress for missing or developing skills."""

    __tablename__ = "learning_progress"
    __table_args__ = (db.UniqueConstraint("user_id", "skill_name", name="uq_user_learning_skill"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    skill_name = db.Column(db.String(120), nullable=False)
    priority = db.Column(db.String(30), nullable=False, default="medium")  # high | medium | low
    status = db.Column(db.String(30), nullable=False, default="not_started")  # not_started | learning | practicing | completed
    notes = db.Column(db.Text, nullable=False, default="")
    resource_hint = db.Column(db.String(300), nullable=False, default="")
    confirmed_for_profile = db.Column(db.Boolean, default=False, nullable=False)

    user = db.relationship("User", back_populates="learning_progress")


class JobApplication(TimestampMixin, db.Model):
    """Job application tracker record."""

    __tablename__ = "job_applications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    company = db.Column(db.String(200), nullable=False)
    job_title = db.Column(db.String(200), nullable=False)
    location = db.Column(db.String(150), nullable=False, default="")
    job_url = db.Column(db.String(400), nullable=False, default="")
    status = db.Column(db.String(30), nullable=False, default="interested")
    applied_date = db.Column(db.Date, nullable=True)
    deadline_date = db.Column(db.Date, nullable=True)
    notes = db.Column(db.Text, nullable=False, default="")

    job_description_id = db.Column(db.Integer, db.ForeignKey("job_descriptions.id", ondelete="SET NULL"), nullable=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    cover_letter_id = db.Column(db.Integer, db.ForeignKey("cover_letters.id", ondelete="SET NULL"), nullable=True)

    user = db.relationship("User", back_populates="job_applications")
    job_description = db.relationship("JobDescription")
    resume = db.relationship("Resume")
    cover_letter = db.relationship("CoverLetter")
