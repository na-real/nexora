"""User, authentication, and comprehensive career profile models."""

from __future__ import annotations

from flask_login import UserMixin

from app.extensions import db, login_manager
from app.models import TimestampMixin, utcnow


class User(UserMixin, TimestampMixin, db.Model):
    """Registered NEXORA user account."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)

    profile = db.relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    educations = db.relationship("Education", back_populates="user", order_by="Education.display_order", cascade="all, delete-orphan")
    experiences = db.relationship("Experience", back_populates="user", order_by="Experience.display_order", cascade="all, delete-orphan")
    projects = db.relationship("Project", back_populates="user", order_by="Project.display_order", cascade="all, delete-orphan")
    skills = db.relationship("Skill", back_populates="user", order_by="Skill.display_order", cascade="all, delete-orphan")
    certifications = db.relationship("Certification", back_populates="user", order_by="Certification.display_order", cascade="all, delete-orphan")
    additional_items = db.relationship("AdditionalItem", back_populates="user", order_by="AdditionalItem.display_order", cascade="all, delete-orphan")

    resumes = db.relationship("Resume", back_populates="user", cascade="all, delete-orphan")
    job_descriptions = db.relationship("JobDescription", back_populates="user", cascade="all, delete-orphan")
    tailoring_sessions = db.relationship("TailoringSession", back_populates="user", cascade="all, delete-orphan")
    cover_letters = db.relationship("CoverLetter", back_populates="user", cascade="all, delete-orphan")
    ats_analyses = db.relationship("ATSAnalysis", back_populates="user", cascade="all, delete-orphan")
    skill_gaps = db.relationship("SkillGap", back_populates="user", cascade="all, delete-orphan")
    learning_progress = db.relationship("LearningProgress", back_populates="user", cascade="all, delete-orphan")
    job_applications = db.relationship("JobApplication", back_populates="user", cascade="all, delete-orphan")
    reset_tokens = db.relationship("PasswordResetToken", back_populates="user", cascade="all, delete-orphan")

    def profile_completion_percentage(self) -> int:
        """Calculate deterministic profile completion percentage from actual stored records."""
        score = 0
        if self.profile:
            if self.profile.full_name and self.profile.email:
                score += 15
            if self.profile.phone or self.profile.location:
                score += 10
            if self.profile.headline or self.profile.summary:
                score += 15
            if self.profile.linkedin_url or self.profile.github_url or self.profile.portfolio_url:
                score += 10
        if self.educations:
            score += 15
        if self.experiences or self.projects:
            score += 20
        if self.skills:
            score += 15
        return min(score, 100)


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    """Flask-Login user loader."""
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return None
    return db.session.get(User, uid)


class PasswordResetToken(TimestampMixin, db.Model):
    """Time-limited password reset token (stored hashed)."""

    __tablename__ = "password_reset_tokens"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    used_at = db.Column(db.DateTime(timezone=True), nullable=True)

    user = db.relationship("User", back_populates="reset_tokens")

    def is_valid(self) -> bool:
        if self.used_at is not None:
            return False
        exp = self.expires_at
        if exp.tzinfo is None:
            from datetime import timezone
            exp = exp.replace(tzinfo=timezone.utc)
        return exp > utcnow()


class UserProfile(TimestampMixin, db.Model):
    """Primary personal & contact source-of-truth profile."""

    __tablename__ = "user_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(150), nullable=False, default="")
    email = db.Column(db.String(255), nullable=False, default="")
    phone = db.Column(db.String(40), nullable=False, default="")
    location = db.Column(db.String(150), nullable=False, default="")
    headline = db.Column(db.String(200), nullable=False, default="")
    summary = db.Column(db.Text, nullable=False, default="")
    linkedin_url = db.Column(db.String(300), nullable=False, default="")
    github_url = db.Column(db.String(300), nullable=False, default="")
    portfolio_url = db.Column(db.String(300), nullable=False, default="")

    user = db.relationship("User", back_populates="profile")

    def to_dict(self) -> dict:
        return {
            "full_name": self.full_name,
            "email": self.email,
            "phone": self.phone,
            "location": self.location,
            "headline": self.headline,
            "summary": self.summary,
            "linkedin_url": self.linkedin_url,
            "github_url": self.github_url,
            "portfolio_url": self.portfolio_url,
        }


class Education(TimestampMixin, db.Model):
    """Verified user education entries."""

    __tablename__ = "educations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    institution = db.Column(db.String(200), nullable=False)
    degree = db.Column(db.String(150), nullable=False)
    field_of_study = db.Column(db.String(150), nullable=False, default="")
    start_date = db.Column(db.String(40), nullable=False, default="")
    graduation_date = db.Column(db.String(40), nullable=False, default="")
    gpa = db.Column(db.String(30), nullable=False, default="")
    coursework = db.Column(db.Text, nullable=False, default="")
    display_order = db.Column(db.Integer, default=0, nullable=False)

    user = db.relationship("User", back_populates="educations")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "institution": self.institution,
            "degree": self.degree,
            "field_of_study": self.field_of_study,
            "start_date": self.start_date,
            "graduation_date": self.graduation_date,
            "gpa": self.gpa,
            "coursework": self.coursework,
            "display_order": self.display_order,
        }


class Experience(TimestampMixin, db.Model):
    """Verified user work experience entries."""

    __tablename__ = "experiences"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    company = db.Column(db.String(200), nullable=False)
    position = db.Column(db.String(150), nullable=False)
    location = db.Column(db.String(120), nullable=False, default="")
    start_date = db.Column(db.String(40), nullable=False, default="")
    end_date = db.Column(db.String(40), nullable=False, default="")
    is_current = db.Column(db.Boolean, default=False, nullable=False)
    responsibilities = db.Column(db.Text, nullable=False, default="")
    achievements = db.Column(db.Text, nullable=False, default="")
    technologies = db.Column(db.String(400), nullable=False, default="")
    display_order = db.Column(db.Integer, default=0, nullable=False)

    user = db.relationship("User", back_populates="experiences")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "company": self.company,
            "position": self.position,
            "location": self.location,
            "start_date": self.start_date,
            "end_date": "Present" if self.is_current else self.end_date,
            "is_current": self.is_current,
            "responsibilities": self.responsibilities,
            "achievements": self.achievements,
            "technologies": self.technologies,
            "display_order": self.display_order,
        }


class Project(TimestampMixin, db.Model):
    """Verified user projects."""

    __tablename__ = "projects"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    technologies = db.Column(db.String(400), nullable=False, default="")
    responsibilities = db.Column(db.Text, nullable=False, default="")
    outcomes = db.Column(db.Text, nullable=False, default="")
    github_url = db.Column(db.String(300), nullable=False, default="")
    demo_url = db.Column(db.String(300), nullable=False, default="")
    display_order = db.Column(db.Integer, default=0, nullable=False)

    user = db.relationship("User", back_populates="projects")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "technologies": self.technologies,
            "responsibilities": self.responsibilities,
            "outcomes": self.outcomes,
            "github_url": self.github_url,
            "demo_url": self.demo_url,
            "display_order": self.display_order,
        }


class Skill(TimestampMixin, db.Model):
    """Verified user skills with category and proficiency."""

    __tablename__ = "skills"
    __table_args__ = (db.UniqueConstraint("user_id", "name", name="uq_user_skill_name"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50), nullable=False, default="technical")
    proficiency = db.Column(db.String(40), nullable=False, default="intermediate")
    is_confirmed = db.Column(db.Boolean, default=True, nullable=False)
    supporting_evidence = db.Column(db.Text, nullable=False, default="")
    display_order = db.Column(db.Integer, default=0, nullable=False)

    user = db.relationship("User", back_populates="skills")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "proficiency": self.proficiency,
            "is_confirmed": self.is_confirmed,
            "supporting_evidence": self.supporting_evidence,
            "display_order": self.display_order,
        }


class Certification(TimestampMixin, db.Model):
    """Verified user certifications."""

    __tablename__ = "certifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    issuer = db.Column(db.String(200), nullable=False, default="")
    issue_date = db.Column(db.String(40), nullable=False, default="")
    expiry_date = db.Column(db.String(40), nullable=False, default="")
    credential_id = db.Column(db.String(120), nullable=False, default="")
    credential_url = db.Column(db.String(300), nullable=False, default="")
    display_order = db.Column(db.Integer, default=0, nullable=False)

    user = db.relationship("User", back_populates="certifications")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "issuer": self.issuer,
            "issue_date": self.issue_date,
            "expiry_date": self.expiry_date,
            "credential_id": self.credential_id,
            "credential_url": self.credential_url,
            "display_order": self.display_order,
        }


class AdditionalItem(TimestampMixin, db.Model):
    """Awards, publications, volunteering, and extracurricular activities."""

    __tablename__ = "additional_items"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    item_type = db.Column(db.String(40), nullable=False, default="award")
    title = db.Column(db.String(200), nullable=False)
    organization = db.Column(db.String(200), nullable=False, default="")
    date_label = db.Column(db.String(60), nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")
    link = db.Column(db.String(300), nullable=False, default="")
    display_order = db.Column(db.Integer, default=0, nullable=False)

    user = db.relationship("User", back_populates="additional_items")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "item_type": self.item_type,
            "title": self.title,
            "organization": self.organization,
            "date_label": self.date_label,
            "description": self.description,
            "link": self.link,
            "display_order": self.display_order,
        }
