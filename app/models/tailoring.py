"""TailoringSession, TailoringSuggestion, and SuggestionApproval models."""

from __future__ import annotations

from app.extensions import db
from app.models import TimestampMixin, utcnow


class TailoringSession(TimestampMixin, db.Model):
    """Represents one AI tailoring analysis between a resume and a target job description."""

    __tablename__ = "tailoring_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True)
    job_description_id = db.Column(db.Integer, db.ForeignKey("job_descriptions.id", ondelete="CASCADE"), nullable=False, index=True)
    tailored_resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)

    status = db.Column(db.String(30), nullable=False, default="in_review")  # in_review | applied | archived
    is_demo_mode = db.Column(db.Boolean, default=False, nullable=False)
    comparison_json = db.Column(db.JSON, nullable=False, default=dict)
    proposed_snapshot_json = db.Column(db.JSON, nullable=False, default=dict)
    missing_skills_json = db.Column(db.JSON, nullable=False, default=dict)

    user = db.relationship("User", back_populates="tailoring_sessions")
    original_resume = db.relationship("Resume", foreign_keys=[resume_id])
    tailored_resume = db.relationship("Resume", foreign_keys=[tailored_resume_id])
    job_description = db.relationship("JobDescription")
    suggestions = db.relationship(
        "TailoringSuggestion",
        back_populates="session",
        order_by="TailoringSuggestion.id",
        cascade="all, delete-orphan",
    )


class TailoringSuggestion(TimestampMixin, db.Model):
    """Individual proposed modification for a specific resume section."""

    __tablename__ = "tailoring_suggestions"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("tailoring_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    section_key = db.Column(db.String(60), nullable=False)
    section_title = db.Column(db.String(120), nullable=False)
    original_text = db.Column(db.Text, nullable=False, default="")
    proposed_text = db.Column(db.Text, nullable=False)
    edited_text = db.Column(db.Text, nullable=True)
    reason = db.Column(db.Text, nullable=False, default="")
    related_requirement = db.Column(db.String(300), nullable=False, default="")
    supporting_evidence = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(20), nullable=False, default="pending")  # pending | approved | rejected | edited

    session = db.relationship("TailoringSession", back_populates="suggestions")
    approvals = db.relationship("SuggestionApproval", back_populates="suggestion", cascade="all, delete-orphan")

    @property
    def effective_text(self) -> str:
        """Return user-edited text when status is edited, else proposed text."""
        if self.status == "edited" and self.edited_text is not None:
            return self.edited_text
        return self.proposed_text


class SuggestionApproval(TimestampMixin, db.Model):
    """Audit log entry recording every approval, rejection, or edit decision made by the user."""

    __tablename__ = "suggestion_approvals"

    id = db.Column(db.Integer, primary_key=True)
    suggestion_id = db.Column(db.Integer, db.ForeignKey("tailoring_suggestions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    action = db.Column(db.String(20), nullable=False)  # approved | rejected | edited
    final_text = db.Column(db.Text, nullable=False, default="")
    decided_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    suggestion = db.relationship("TailoringSuggestion", back_populates="approvals")
