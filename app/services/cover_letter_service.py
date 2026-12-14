"""Cover Letter Studio generation and versioning service."""

from __future__ import annotations

from app.extensions import db
from app.models.career import CoverLetter
from app.models.job import JobDescription
from app.models.resume import Resume
from app.models.user import User
from app.services.ai_service import generate_cover_letter
from app.services.profile_service import serialize_user_profile


ALLOWED_TONES = ("professional", "confident", "enthusiastic", "concise", "formal")


def create_ai_cover_letter(
    user: User,
    company_name: str,
    job_title: str,
    tone: str = "professional",
    resume: Resume | None = None,
    job: JobDescription | None = None,
    custom_title: str | None = None,
) -> CoverLetter:
    """Generate and persist a personalized cover letter grounded in verified profile & approved resume."""
    safe_tone = tone if tone in ALLOWED_TONES else "professional"
    profile_data = serialize_user_profile(user)
    resume_snapshot = resume.snapshot_dict() if resume else {"sections": []}
    job_analysis = job.analysis.to_dict() if (job and job.analysis) else {
        "extracted_title": job_title,
        "extracted_company": company_name,
        "required_skills": [],
        "responsibilities": [],
    }

    resolved_company = (company_name or (job.company if job else "")).strip()
    resolved_role = (job_title or (job.title if job else "")).strip() or "Target Position"

    generated, demo_mode = generate_cover_letter(
        profile_data=profile_data,
        resume_snapshot=resume_snapshot,
        company_name=resolved_company,
        job_title=resolved_role,
        job_analysis=job_analysis,
        tone=safe_tone,
    )

    title = (custom_title or "").strip() or (
        f"Cover Letter — {resolved_role}" + (f" at {resolved_company}" if resolved_company else "")
    )
    existing_count = CoverLetter.query.filter_by(user_id=user.id, job_title=resolved_role, company_name=resolved_company).count()

    cl = CoverLetter(
        user_id=user.id,
        resume_id=resume.id if resume else None,
        job_description_id=job.id if job else None,
        title=title[:200],
        company_name=resolved_company[:200],
        job_title=resolved_role[:200],
        tone=safe_tone,
        content=generated.full_text,
        version_number=existing_count + 1,
        is_demo_mode=demo_mode,
    )
    db.session.add(cl)
    db.session.commit()
    return cl
