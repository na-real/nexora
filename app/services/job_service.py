"""Job Description ingestion, analysis, and editing service."""

from __future__ import annotations

from typing import Any

from app.extensions import db
from app.models.job import JobAnalysis, JobDescription
from app.models.user import User
from app.services.ai_service import extract_job_description


def create_and_analyze_job(
    user: User,
    title: str,
    company: str,
    location: str,
    raw_text: str,
    source_type: str = "paste",
    original_filename: str | None = None,
) -> JobDescription:
    """Persist a job description and run AI/deterministic requirement extraction."""
    cleaned_text = (raw_text or "").strip()
    if len(cleaned_text) < 20:
        raise ValueError("Job description text must be at least 20 characters long.")

    extracted, demo_mode = extract_job_description(
        cleaned_text,
        title_hint=title.strip(),
        company_hint=company.strip(),
    )

    resolved_title = (title.strip() or extracted.extracted_title or "Target Role")[:200]
    resolved_company = (company.strip() or extracted.extracted_company or "")[:200]

    jd = JobDescription(
        user_id=user.id,
        title=resolved_title,
        company=resolved_company,
        location=location.strip()[:150],
        raw_text=cleaned_text,
        source_type=source_type,
        original_filename=original_filename,
    )
    db.session.add(jd)
    db.session.flush()

    analysis = JobAnalysis(
        job_description_id=jd.id,
        extracted_title=resolved_title,
        extracted_company=resolved_company,
        required_skills=extracted.required_skills,
        preferred_skills=extracted.preferred_skills,
        technical_skills=extracted.technical_skills,
        soft_skills=extracted.soft_skills,
        responsibilities=extracted.responsibilities,
        required_experience=extracted.required_experience[:300],
        education_requirements=extracted.education_requirements[:300],
        tools_technologies=extracted.tools_technologies,
        certifications=extracted.certifications,
        important_keywords=extracted.important_keywords,
        is_demo_mode=demo_mode,
        user_edited=False,
    )
    db.session.add(analysis)
    db.session.commit()
    return jd


def update_job_analysis(analysis: JobAnalysis, payload: dict[str, Any]) -> JobAnalysis:
    """Allow the user to edit and correct extracted job requirements."""
    def _clean_list(val: Any) -> list[str]:
        if isinstance(val, list):
            return [str(x).strip() for x in val if str(x).strip()]
        if isinstance(val, str):
            return [x.strip() for x in val.replace("\n", ",").split(",") if x.strip()]
        return []

    if "extracted_title" in payload:
        analysis.extracted_title = str(payload["extracted_title"]).strip()[:200]
        analysis.job_description.title = analysis.extracted_title or analysis.job_description.title
    if "extracted_company" in payload:
        analysis.extracted_company = str(payload["extracted_company"]).strip()[:200]
        analysis.job_description.company = analysis.extracted_company
    if "required_skills" in payload:
        analysis.required_skills = _clean_list(payload["required_skills"])
    if "preferred_skills" in payload:
        analysis.preferred_skills = _clean_list(payload["preferred_skills"])
    if "technical_skills" in payload:
        analysis.technical_skills = _clean_list(payload["technical_skills"])
    if "soft_skills" in payload:
        analysis.soft_skills = _clean_list(payload["soft_skills"])
    if "tools_technologies" in payload:
        analysis.tools_technologies = _clean_list(payload["tools_technologies"])
    if "certifications" in payload:
        analysis.certifications = _clean_list(payload["certifications"])
    if "important_keywords" in payload:
        analysis.important_keywords = _clean_list(payload["important_keywords"])
    if "responsibilities" in payload:
        val = payload["responsibilities"]
        if isinstance(val, list):
            analysis.responsibilities = [str(x).strip() for x in val if str(x).strip()]
        elif isinstance(val, str):
            analysis.responsibilities = [x.strip() for x in val.splitlines() if x.strip()]
    if "required_experience" in payload:
        analysis.required_experience = str(payload["required_experience"]).strip()[:300]
    if "education_requirements" in payload:
        analysis.education_requirements = str(payload["education_requirements"]).strip()[:300]

    analysis.user_edited = True
    db.session.commit()
    return analysis


def reanalyze_job_description(job: JobDescription, raw_text: str) -> JobDescription:
    """Update raw job description text and re-run requirement extraction."""
    cleaned_text = (raw_text or "").strip()
    if len(cleaned_text) < 20:
        raise ValueError("Job description text must be at least 20 characters long.")

    extracted, demo_mode = extract_job_description(
        cleaned_text,
        title_hint=job.title,
        company_hint=job.company,
    )
    job.raw_text = cleaned_text

    if job.analysis is None:
        job.analysis = JobAnalysis(job_description_id=job.id)
        db.session.add(job.analysis)

    job.analysis.extracted_title = job.title or extracted.extracted_title
    job.analysis.extracted_company = job.company or extracted.extracted_company
    job.analysis.required_skills = extracted.required_skills
    job.analysis.preferred_skills = extracted.preferred_skills
    job.analysis.technical_skills = extracted.technical_skills
    job.analysis.soft_skills = extracted.soft_skills
    job.analysis.responsibilities = extracted.responsibilities
    job.analysis.required_experience = extracted.required_experience[:300]
    job.analysis.education_requirements = extracted.education_requirements[:300]
    job.analysis.tools_technologies = extracted.tools_technologies
    job.analysis.certifications = extracted.certifications
    job.analysis.important_keywords = extracted.important_keywords
    job.analysis.is_demo_mode = demo_mode
    job.analysis.user_edited = False
    db.session.commit()
    return job
