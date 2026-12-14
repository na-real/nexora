"""Resume, ResumeSection, and ResumeVersion models."""

from __future__ import annotations

from app.extensions import db
from app.models import TimestampMixin


class Resume(TimestampMixin, db.Model):
    """Top-level resume document owned by a user."""

    __tablename__ = "resumes"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False, default="Untitled Resume")
    template_key = db.Column(db.String(50), nullable=False, default="classic_professional")
    font_size = db.Column(db.String(20), nullable=False, default="medium")
    spacing = db.Column(db.String(20), nullable=False, default="comfortable")
    is_tailored = db.Column(db.Boolean, default=False, nullable=False)
    parent_resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    target_job_id = db.Column(db.Integer, db.ForeignKey("job_descriptions.id", ondelete="SET NULL"), nullable=True)
    current_version_number = db.Column(db.Integer, default=1, nullable=False)
    source_type = db.Column(db.String(30), nullable=False, default="scratch")  # scratch | imported | tailored | duplicated
    uploaded_file_path = db.Column(db.String(300), nullable=True)

    user = db.relationship("User", back_populates="resumes")
    sections = db.relationship(
        "ResumeSection",
        back_populates="resume",
        order_by="ResumeSection.display_order",
        cascade="all, delete-orphan",
    )
    versions = db.relationship(
        "ResumeVersion",
        back_populates="resume",
        order_by="ResumeVersion.version_number.desc()",
        cascade="all, delete-orphan",
    )
    target_job = db.relationship("JobDescription", foreign_keys=[target_job_id])
    parent_resume = db.relationship("Resume", remote_side=[id], uselist=False)

    def snapshot_dict(self) -> dict:
        """Build a deterministic JSON-serializable snapshot of this resume's current sections and style."""
        return {
            "title": self.title,
            "template_key": self.template_key,
            "font_size": self.font_size,
            "spacing": self.spacing,
            "sections": [s.to_dict() for s in sorted(self.sections, key=lambda x: x.display_order)],
        }


class ResumeSection(TimestampMixin, db.Model):
    """Structured section within a resume."""

    __tablename__ = "resume_sections"

    id = db.Column(db.Integer, primary_key=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True)
    section_key = db.Column(db.String(60), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    content_json = db.Column(db.JSON, nullable=False, default=dict)
    display_order = db.Column(db.Integer, default=0, nullable=False)
    is_visible = db.Column(db.Boolean, default=True, nullable=False)

    resume = db.relationship("Resume", back_populates="sections")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "section_key": self.section_key,
            "title": self.title,
            "content_json": self.content_json or {},
            "display_order": self.display_order,
            "is_visible": self.is_visible,
        }


class ResumeVersion(TimestampMixin, db.Model):
    """Immutable snapshot of a resume version for history and restoration."""

    __tablename__ = "resume_versions"
    __table_args__ = (db.UniqueConstraint("resume_id", "version_number", name="uq_resume_version_num"),)

    id = db.Column(db.Integer, primary_key=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number = db.Column(db.Integer, nullable=False)
    label = db.Column(db.String(120), nullable=False, default="Version 1")
    source = db.Column(db.String(40), nullable=False, default="manual")  # original | manual | tailored | restored
    change_summary = db.Column(db.Text, nullable=False, default="")
    snapshot_json = db.Column(db.JSON, nullable=False)

    resume = db.relationship("Resume", back_populates="versions")
