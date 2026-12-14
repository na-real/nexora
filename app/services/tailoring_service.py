"""AI Resume Tailoring workflow and transactional Approval Center service."""

from __future__ import annotations

import copy
from typing import Any

from app.extensions import db
from app.models.job import JobDescription
from app.models.resume import Resume, ResumeSection, ResumeVersion
from app.models.tailoring import SuggestionApproval, TailoringSession, TailoringSuggestion
from app.models.user import User
from app.services.ai_service import (
    compare_resume_and_job,
    generate_resume_improvements,
    identify_skill_gaps,
)
from app.services.profile_service import get_confirmed_skill_names, serialize_user_profile


def _apply_suggestion_to_snapshot(snapshot: dict[str, Any], section_key: str, text_to_apply: str) -> None:
    """Apply a single suggestion payload cleanly to a mutable resume snapshot dict."""
    base_key = section_key.split("#", 1)[0]
    item_idx = 0
    if "#" in section_key:
        try:
            item_idx = max(0, int(section_key.split("#", 1)[1]))
        except ValueError:
            item_idx = 0

    if base_key == "section_order":
        desired_keys = [k.strip() for k in text_to_apply.split(",") if k.strip()]
        order_lookup = {k: i for i, k in enumerate(desired_keys)}
        next_tail = len(desired_keys)
        for sec in snapshot.get("sections", []):
            key = sec.get("section_key")
            if key in order_lookup:
                sec["display_order"] = order_lookup[key]
            else:
                sec["display_order"] = next_tail
                next_tail += 1
        snapshot["sections"] = sorted(snapshot.get("sections", []), key=lambda s: s.get("display_order", 0))
        return

    for sec in snapshot.get("sections", []):
        if sec.get("section_key") != base_key:
            continue
        if base_key == "summary":
            sec["content_json"] = {"text": text_to_apply}
        elif base_key == "skills":
            items = [x.strip() for x in text_to_apply.split(",") if x.strip()]
            existing_groups = sec.get("content_json", {}).get("groups", {})
            sec["content_json"] = {"items": items, "groups": existing_groups}
        elif base_key == "experience":
            items = sec.get("content_json", {}).get("items", [])
            if 0 <= item_idx < len(items):
                items[item_idx]["responsibilities"] = text_to_apply
        elif base_key == "projects":
            items = sec.get("content_json", {}).get("items", [])
            if 0 <= item_idx < len(items):
                items[item_idx]["description"] = text_to_apply


def build_live_tailored_preview(session: TailoringSession) -> dict[str, Any]:
    """Build an in-memory preview snapshot applying only currently approved or edited suggestions."""
    preview = copy.deepcopy(session.original_resume.snapshot_dict())
    for sug in session.suggestions:
        if sug.status in ("approved", "edited"):
            _apply_suggestion_to_snapshot(preview, sug.section_key, sug.effective_text)
    return preview


def start_tailoring_session(
    user: User,
    resume: Resume,
    job: JobDescription,
) -> TailoringSession:
    """Compare resume + verified profile against job analysis and prepare proposed suggestions.

    NEVER modifies the original resume.
    """
    profile_data = serialize_user_profile(user)
    resume_snapshot = resume.snapshot_dict()
    job_analysis_dict = job.analysis.to_dict() if job.analysis else {
        "extracted_title": job.title,
        "extracted_company": job.company,
        "required_skills": [],
        "preferred_skills": [],
        "tools_technologies": [],
        "important_keywords": [],
        "responsibilities": [],
    }

    comparison, demo1 = compare_resume_and_job(resume_snapshot, profile_data, job_analysis_dict)
    improvements, demo2 = generate_resume_improvements(resume_snapshot, profile_data, job_analysis_dict, comparison)

    confirmed_skills = get_confirmed_skill_names(user)
    # Include existing skills already on the resume if not yet in profile skills
    for sec in resume_snapshot.get("sections", []):
        if sec.get("section_key") == "skills":
            for item in (sec.get("content_json") or {}).get("items", []):
                if isinstance(item, str) and item not in confirmed_skills:
                    confirmed_skills.append(item)

    skill_gaps, demo3 = identify_skill_gaps(confirmed_skills, job_analysis_dict)
    used_demo = demo1 or demo2 or demo3

    # Build a preview snapshot with proposed improvements (still NOT applied to original resume)
    proposed_snapshot = copy.deepcopy(resume_snapshot)
    for sug in improvements.suggestions:
        _apply_suggestion_to_snapshot(proposed_snapshot, sug.section_key, sug.proposed_text)

    session = TailoringSession(
        user_id=user.id,
        resume_id=resume.id,
        job_description_id=job.id,
        status="in_review",
        is_demo_mode=used_demo,
        comparison_json=comparison.model_dump(),
        proposed_snapshot_json=proposed_snapshot,
        missing_skills_json=skill_gaps.model_dump(),
    )
    db.session.add(session)
    db.session.flush()

    for sug in improvements.suggestions:
        db.session.add(
            TailoringSuggestion(
                session_id=session.id,
                section_key=sug.section_key,
                section_title=sug.section_title,
                original_text=sug.original_text,
                proposed_text=sug.proposed_text,
                reason=sug.reason,
                related_requirement=sug.related_requirement,
                supporting_evidence=sug.supporting_evidence,
                status="pending",
            )
        )

    db.session.commit()
    return session


def record_suggestion_decision(
    suggestion: TailoringSuggestion,
    user_id: int,
    action: str,
    edited_text: str | None = None,
) -> TailoringSuggestion:
    """Update a single suggestion status and write an immutable SuggestionApproval audit record."""
    if action not in ("approved", "rejected", "edited"):
        raise ValueError("Invalid suggestion decision action.")

    if action == "edited":
        if edited_text is None or not edited_text.strip():
            raise ValueError("Edited text cannot be empty.")
        suggestion.edited_text = edited_text.strip()
        suggestion.status = "edited"
        final_text = suggestion.edited_text
    elif action == "approved":
        suggestion.status = "approved"
        final_text = suggestion.proposed_text
    else:
        suggestion.status = "rejected"
        final_text = suggestion.original_text

    db.session.add(
        SuggestionApproval(
            suggestion_id=suggestion.id,
            user_id=user_id,
            action=action,
            final_text=final_text,
        )
    )
    db.session.commit()
    return suggestion


def bulk_decide_suggestions(session: TailoringSession, user_id: int, action: str) -> int:
    """Approve or reject all suggestions in a tailoring session."""
    if action not in ("approved", "rejected"):
        raise ValueError("Bulk action must be 'approved' or 'rejected'.")
    count = 0
    for sug in session.suggestions:
        sug.status = action
        db.session.add(
            SuggestionApproval(
                suggestion_id=sug.id,
                user_id=user_id,
                action=action,
                final_text=sug.proposed_text if action == "approved" else sug.original_text,
            )
        )
        count += 1
    db.session.commit()
    return count


def apply_approved_changes_transactionally(
    session: TailoringSession,
    user: User,
    new_title: str | None = None,
) -> Resume:
    """Apply ONLY approved/edited suggestions inside a DB transaction to create a NEW tailored Resume.

    The original resume remains completely unchanged.
    """
    approved_sugs = [s for s in session.suggestions if s.status in ("approved", "edited")]
    if not approved_sugs:
        raise ValueError("At least one suggestion must be approved or edited before creating a tailored resume.")

    original = session.original_resume
    base_snapshot = copy.deepcopy(original.snapshot_dict())

    for sug in approved_sugs:
        _apply_suggestion_to_snapshot(base_snapshot, sug.section_key, sug.effective_text)

    job = session.job_description
    resolved_title = (
        new_title.strip()
        if new_title and new_title.strip()
        else f"{original.title} — Tailored for {job.title}"
    )

    try:
        tailored = Resume(
            user_id=user.id,
            title=resolved_title[:200],
            template_key=original.template_key,
            font_size=original.font_size,
            spacing=original.spacing,
            is_tailored=True,
            parent_resume_id=original.id,
            target_job_id=job.id,
            source_type="tailored",
            current_version_number=1,
        )
        db.session.add(tailored)
        db.session.flush()

        for idx, sec_data in enumerate(base_snapshot.get("sections", [])):
            db.session.add(
                ResumeSection(
                    resume_id=tailored.id,
                    section_key=sec_data["section_key"],
                    title=sec_data["title"],
                    content_json=sec_data.get("content_json", {}),
                    display_order=sec_data.get("display_order", idx),
                    is_visible=sec_data.get("is_visible", True),
                )
            )
        db.session.flush()
        db.session.refresh(tailored)

        summary_notes = "; ".join(f"{s.section_title} ({s.status})" for s in approved_sugs)
        db.session.add(
            ResumeVersion(
                resume_id=tailored.id,
                version_number=1,
                label="Approved Tailored v1",
                source="tailored",
                change_summary=f"Created from '{original.title}' for '{job.title}'. Applied: {summary_notes}",
                snapshot_json=tailored.snapshot_dict(),
            )
        )

        session.tailored_resume_id = tailored.id
        session.status = "applied"
        db.session.commit()
        return tailored
    except Exception:
        db.session.rollback()
        raise
