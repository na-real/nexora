"""Skill Gap Analyzer and Learning Roadmap service."""

from __future__ import annotations

from app.extensions import db
from app.models.career import LearningProgress, SkillGap
from app.models.job import JobDescription
from app.models.user import Skill, User
from app.services.ai_service import identify_skill_gaps
from app.services.profile_service import get_confirmed_skill_names


def analyze_skill_gaps_for_job(user: User, job: JobDescription) -> SkillGap:
    """Compare user's confirmed profile skills against a target job's requirements."""
    confirmed = get_confirmed_skill_names(user)
    job_analysis_dict = job.analysis.to_dict() if job.analysis else {
        "required_skills": [],
        "preferred_skills": [],
        "tools_technologies": [],
    }
    schema_res, demo_mode = identify_skill_gaps(confirmed, job_analysis_dict)

    record = SkillGap(
        user_id=user.id,
        job_description_id=job.id,
        matched_skills=schema_res.matched_skills,
        existing_additional_skills=schema_res.existing_additional_skills,
        missing_mandatory_skills=schema_res.missing_mandatory_skills,
        missing_preferred_skills=schema_res.missing_preferred_skills,
        skills_requiring_confirmation=schema_res.skills_requiring_confirmation,
        learning_priorities=[item.model_dump() for item in schema_res.learning_priorities],
        is_demo_mode=demo_mode,
    )
    db.session.add(record)

    # Ensure LearningProgress items exist for missing skills without marking them as verified profile skills
    existing_lp = {lp.skill_name.lower(): lp for lp in user.learning_progress}
    for skill_name in schema_res.missing_mandatory_skills:
        if skill_name.lower() not in existing_lp:
            lp = LearningProgress(
                user_id=user.id,
                skill_name=skill_name,
                priority="high",
                status="not_started",
                resource_hint=f"Mandatory requirement for {job.title}",
            )
            db.session.add(lp)
            existing_lp[skill_name.lower()] = lp

    for skill_name in schema_res.missing_preferred_skills:
        if skill_name.lower() not in existing_lp:
            lp = LearningProgress(
                user_id=user.id,
                skill_name=skill_name,
                priority="medium",
                status="not_started",
                resource_hint=f"Preferred skill for {job.title}",
            )
            db.session.add(lp)
            existing_lp[skill_name.lower()] = lp

    db.session.commit()
    return record


def confirm_skill_into_profile(
    user: User,
    skill_name: str,
    proficiency: str = "intermediate",
    supporting_evidence: str = "",
    category: str = "technical",
) -> Skill:
    """Explicitly promote a skill into the user's verified profile ONLY after user confirmation."""
    clean_name = skill_name.strip()
    if not clean_name:
        raise ValueError("Skill name is required.")

    existing = Skill.query.filter(
        Skill.user_id == user.id,
        db.func.lower(Skill.name) == clean_name.lower(),
    ).first()
    if existing:
        existing.is_confirmed = True
        existing.proficiency = proficiency
        if supporting_evidence.strip():
            existing.supporting_evidence = supporting_evidence.strip()
        skill_obj = existing
    else:
        skill_obj = Skill(
            user_id=user.id,
            name=clean_name,
            category=category,
            proficiency=proficiency,
            is_confirmed=True,
            supporting_evidence=supporting_evidence.strip(),
            display_order=len(user.skills),
        )
        db.session.add(skill_obj)

    lp = LearningProgress.query.filter(
        LearningProgress.user_id == user.id,
        db.func.lower(LearningProgress.skill_name) == clean_name.lower(),
    ).first()
    if lp:
        lp.confirmed_for_profile = True
        lp.status = "completed"

    db.session.commit()
    return skill_obj
