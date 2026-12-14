"""Deterministic + AI-assisted ATS Resume Compatibility Analyzer service."""

from __future__ import annotations

import json
import re
from typing import Any

from app.extensions import db
from app.models.career import ATSAnalysis
from app.models.job import JobDescription
from app.models.resume import Resume
from app.models.user import User
from app.services.ai_service import generate_ats_feedback


def _flatten_resume_text(snapshot: dict[str, Any]) -> str:
    parts: list[str] = []
    for sec in snapshot.get("sections", []):
        if not sec.get("is_visible", True):
            continue
        parts.append(sec.get("title", ""))
        parts.append(json.dumps(sec.get("content_json", {}), ensure_ascii=False))
    return " ".join(parts)


def run_ats_analysis(
    user: User,
    resume: Resume,
    job: JobDescription | None = None,
) -> ATSAnalysis:
    """Evaluate a resume's estimated ATS compatibility using deterministic metrics + AI feedback."""
    snapshot = resume.snapshot_dict()
    sections = snapshot.get("sections", [])
    sec_map = {s.get("section_key"): s for s in sections if s.get("is_visible", True)}
    full_text = _flatten_resume_text(snapshot)
    lowered_text = full_text.lower()

    warnings: list[str] = []
    suggestions: list[str] = []

    # 1. Section structure score (0-25)
    core_keys = ["contact", "summary", "education", "skills"]
    has_work_or_proj = ("experience" in sec_map and bool((sec_map["experience"].get("content_json") or {}).get("items"))) or (
        "projects" in sec_map and bool((sec_map["projects"].get("content_json") or {}).get("items"))
    )
    present_core = sum(1 for k in core_keys if k in sec_map)
    structure_pct = int(((present_core + (1 if has_work_or_proj else 0)) / 5.0) * 100)
    if "summary" not in sec_map:
        warnings.append("Missing a Professional Summary section.")
    if not has_work_or_proj:
        warnings.append("Neither Work Experience nor Projects contains entries.")

    # 2. Contact info check (0-15 points)
    contact_data = (sec_map.get("contact") or {}).get("content_json") or {}
    contact_pts = 0
    if contact_data.get("full_name"):
        contact_pts += 4
    else:
        warnings.append("Full name is missing from the Contact section.")
    if contact_data.get("email"):
        contact_pts += 5
    else:
        warnings.append("Email address is missing from the Contact section.")
    if contact_data.get("phone") or contact_data.get("location"):
        contact_pts += 3
    if contact_data.get("linkedin_url") or contact_data.get("github_url"):
        contact_pts += 3

    # 3. Readability & formatting consistency (0-20 points -> scaled to 0-100 readability_score)
    word_tokens = re.findall(r"\b[a-zA-Z0-9+#.-]+\b", re.sub(r'[{}"\[\]:,]', " ", full_text))
    word_count = len(word_tokens)
    readability_pts = 12
    if 150 <= word_count <= 1100:
        readability_pts += 5
    elif word_count < 150:
        warnings.append("Resume content is relatively brief; add concrete project or experience details.")
        suggestions.append("Expand experience or project bullets to describe scope, tools, and outcomes.")
    else:
        warnings.append("Resume text is dense; ensure concise bullet phrasing for 1-2 page readability.")

    if len(sec_map.get("skills", {}).get("content_json", {}).get("items", [])) >= 4:
        readability_pts += 3
    else:
        suggestions.append("List at least 4–8 verified technical or role-relevant skills clearly.")
    readability_score = min(100, int((readability_pts / 20.0) * 100))

    # 4. Keyword & Skills Match (0-40 points)
    matched_keywords: list[str] = []
    missing_keywords: list[str] = []
    job_analysis_dict: dict[str, Any] | None = None

    if job and job.analysis:
        job_analysis_dict = job.analysis.to_dict()
        target_terms = list(dict.fromkeys(
            (job.analysis.required_skills or [])
            + (job.analysis.preferred_skills or [])
            + (job.analysis.tools_technologies or [])
            + (job.analysis.important_keywords or [])
        ))
        req_skills = list(dict.fromkeys((job.analysis.required_skills or []) + (job.analysis.tools_technologies or [])))
    else:
        target_terms = []
        req_skills = []

    if target_terms:
        for term in target_terms:
            pattern = r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])"
            if re.search(pattern, lowered_text):
                matched_keywords.append(term)
            else:
                missing_keywords.append(term)
        keyword_match_pct = round((len(matched_keywords) / len(target_terms)) * 100.0, 1)
    else:
        # Standalone evaluation without a target JD
        keyword_match_pct = 75.0 if word_count >= 120 else 50.0
        suggestions.append("Select a target Job Description to compute role-specific keyword coverage.")

    if req_skills:
        matched_req = [
            s for s in req_skills
            if re.search(r"(?<![a-z0-9])" + re.escape(s.lower()) + r"(?![a-z0-9])", lowered_text)
        ]
        skills_match_pct = round((len(matched_req) / len(req_skills)) * 100.0, 1)
    else:
        skills_match_pct = keyword_match_pct

    structure_component = round((structure_pct / 100.0) * 25.0, 1)
    contact_component = float(contact_pts)
    readability_component = float(readability_pts)
    keyword_component = round((keyword_match_pct / 100.0) * 40.0, 1)

    overall_score = int(round(min(100.0, structure_component + contact_component + readability_component + keyword_component)))

    score_explanation = (
        f"Estimated ATS compatibility score ({overall_score}/100) = "
        f"Section Structure ({structure_component}/25) + "
        f"Contact Completeness ({contact_component}/15) + "
        f"Readability & Formatting ({readability_component}/20) + "
        f"Keyword & Skills Alignment ({keyword_component}/40). "
        "Note: This is an automated estimate and does not guarantee passage through any specific employer's ATS."
    )

    metrics = {
        "overall_score": overall_score,
        "keyword_match_pct": keyword_match_pct,
        "skills_match_pct": skills_match_pct,
        "readability_score": readability_score,
        "structure_score": structure_pct,
        "matched_keywords": matched_keywords,
        "missing_keywords": missing_keywords,
        "formatting_warnings": warnings,
        "suggestions": suggestions,
    }

    feedback, demo_mode = generate_ats_feedback(metrics, snapshot, job_analysis_dict)
    combined_suggestions = list(dict.fromkeys(suggestions + feedback.improvement_suggestions))

    record = ATSAnalysis(
        user_id=user.id,
        resume_id=resume.id,
        job_description_id=job.id if job else None,
        overall_score=overall_score,
        keyword_match_pct=keyword_match_pct,
        skills_match_pct=skills_match_pct,
        readability_score=readability_score,
        structure_score=structure_pct,
        matched_keywords=matched_keywords,
        missing_keywords=missing_keywords,
        formatting_warnings=warnings,
        suggestions=combined_suggestions,
        score_explanation=score_explanation,
        ai_feedback=feedback.summary_feedback,
        is_demo_mode=demo_mode,
    )
    db.session.add(record)
    db.session.commit()
    return record
