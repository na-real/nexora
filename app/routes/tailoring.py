"""AI Resume Tailoring Engine & Approval Center blueprint."""

from __future__ import annotations

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db, limiter
from app.models.career import LearningProgress
from app.models.job import JobDescription
from app.models.resume import Resume
from app.models.tailoring import SuggestionApproval, TailoringSession, TailoringSuggestion
from app.services.job_service import create_and_analyze_job
from app.services.skill_gap_service import confirm_skill_into_profile
from app.services.tailoring_service import (
    apply_approved_changes_transactionally,
    build_live_tailored_preview,
    bulk_decide_suggestions,
    record_suggestion_decision,
    start_tailoring_session,
)

tailoring_bp = Blueprint("tailoring", __name__, url_prefix="/tailoring")


@tailoring_bp.route("", methods=["GET"])
@login_required
def index():
    """Select a resume and job description to start AI tailoring, or open past sessions."""
    resumes = Resume.query.filter_by(user_id=current_user.id).order_by(Resume.updated_at.desc()).all()
    jobs = JobDescription.query.filter_by(user_id=current_user.id).order_by(JobDescription.created_at.desc()).all()
    sessions = TailoringSession.query.filter_by(user_id=current_user.id).order_by(TailoringSession.created_at.desc()).all()
    selected_resume_id = request.args.get("resume_id", type=int)
    return render_template(
        "tailoring/index.html",
        resumes=resumes,
        jobs=jobs,
        sessions=sessions,
        selected_resume_id=selected_resume_id,
    )


@tailoring_bp.route("/quick-start", methods=["POST"])
@login_required
@limiter.limit("20 per hour")
def quick_start_session():
    """One-step Job Owl workflow: paste a job description, analyze it, and start tailoring immediately."""
    resume_id = request.form.get("resume_id", type=int)
    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()
    raw_text = (request.form.get("raw_text") or "").strip()
    title = (request.form.get("title") or "").strip()
    company = (request.form.get("company") or "").strip()

    try:
        job = create_and_analyze_job(current_user, title=title, company=company, location="", raw_text=raw_text)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("tailoring.index", resume_id=resume.id)), 400

    session = start_tailoring_session(current_user, resume, job)
    flash("Job analyzed and tailoring suggestions prepared. Review and approve below.", "success")
    return redirect(url_for("tailoring.review_session", session_id=session.id))


@tailoring_bp.route("/start", methods=["POST"])
@login_required
@limiter.limit("20 per hour")
def start_session():
    """Run AI comparison + proposed tailoring suggestions without altering original resume."""
    resume_id = request.form.get("resume_id", type=int)
    job_id = request.form.get("job_id", type=int)

    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()
    job = JobDescription.query.filter_by(id=job_id, user_id=current_user.id).first_or_404()

    session = start_tailoring_session(current_user, resume, job)
    flash("Tailoring suggestions prepared. Review and approve each change below.", "success")
    return redirect(url_for("tailoring.review_session", session_id=session.id))


@tailoring_bp.route("/sessions/<int:session_id>", methods=["GET"])
@login_required
def review_session(session_id: int):
    """Dedicated Approval Center with side-by-side comparison, live preview, and missing skills actions."""
    session = TailoringSession.query.filter_by(id=session_id, user_id=current_user.id).first_or_404()
    suggestion_ids = [s.id for s in session.suggestions]
    approval_history = (
        SuggestionApproval.query.filter(SuggestionApproval.suggestion_id.in_(suggestion_ids))
        .order_by(SuggestionApproval.decided_at.desc())
        .all()
        if suggestion_ids
        else []
    )
    approved_count = sum(1 for s in session.suggestions if s.status in ("approved", "edited"))
    return render_template(
        "tailoring/review.html",
        session=session,
        original_resume=session.original_resume,
        job=session.job_description,
        comparison=session.comparison_json or {},
        missing_skills=session.missing_skills_json or {},
        suggestions=session.suggestions,
        live_preview_snapshot=build_live_tailored_preview(session),
        approval_history=approval_history,
        approved_count=approved_count,
    )


@tailoring_bp.route("/sessions/<int:session_id>/confirm-skill", methods=["POST"])
@login_required
def confirm_skill_from_session(session_id: int):
    """Explicitly confirm a missing skill with supporting evidence into the user's verified profile."""
    session = TailoringSession.query.filter_by(id=session_id, user_id=current_user.id).first_or_404()
    skill_name = (request.form.get("skill_name") or "").strip()
    proficiency = (request.form.get("proficiency") or "intermediate").strip()
    evidence = (request.form.get("supporting_evidence") or "").strip()
    if not evidence:
        flash("Please provide brief supporting evidence (e.g., project or role) to confirm this skill.", "error")
        return redirect(url_for("tailoring.review_session", session_id=session.id)), 400
    try:
        sk = confirm_skill_into_profile(
            current_user,
            skill_name=skill_name,
            proficiency=proficiency,
            supporting_evidence=evidence,
        )
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("tailoring.review_session", session_id=session.id)), 400
    flash(f"Confirmed '{sk.name}' in your verified profile with supporting evidence.", "success")
    return redirect(url_for("tailoring.review_session", session_id=session.id))


@tailoring_bp.route("/sessions/<int:session_id>/learn-skill", methods=["POST"])
@login_required
def add_skill_to_roadmap(session_id: int):
    """Save an unpossessed skill to the learning roadmap without adding it to the resume."""
    session = TailoringSession.query.filter_by(id=session_id, user_id=current_user.id).first_or_404()
    skill_name = (request.form.get("skill_name") or "").strip()
    priority = (request.form.get("priority") or "high").strip()
    if not skill_name:
        flash("Skill name is required.", "error")
        return redirect(url_for("tailoring.review_session", session_id=session.id)), 400

    existing = LearningProgress.query.filter(
        LearningProgress.user_id == current_user.id,
        db.func.lower(LearningProgress.skill_name) == skill_name.lower(),
    ).first()
    if not existing:
        db.session.add(
            LearningProgress(
                user_id=current_user.id,
                skill_name=skill_name[:120],
                priority=priority if priority in ("high", "medium", "low") else "high",
                status="not_started",
                resource_hint=f"Recommended for {session.job_description.title}",
            )
        )
        db.session.commit()
    flash(f"Added '{skill_name}' to your Learning Roadmap (not added to your resume).", "success")
    return redirect(url_for("tailoring.review_session", session_id=session.id))


@tailoring_bp.route("/sessions/<int:session_id>/suggestions/<int:suggestion_id>/decide", methods=["POST"])
@login_required
def decide_suggestion(session_id: int, suggestion_id: int):
    """Approve, reject, or edit an individual AI suggestion."""
    session = TailoringSession.query.filter_by(id=session_id, user_id=current_user.id).first_or_404()
    suggestion = TailoringSuggestion.query.filter_by(id=suggestion_id, session_id=session.id).first_or_404()

    if request.is_json:
        payload = request.get_json(silent=True) or {}
        action = payload.get("action", "")
        edited_text = payload.get("edited_text")
    else:
        action = request.form.get("action", "")
        edited_text = request.form.get("edited_text")

    try:
        record_suggestion_decision(suggestion, current_user.id, action, edited_text)
    except ValueError as exc:
        if request.is_json:
            return jsonify({"error": str(exc)}), 400
        flash(str(exc), "error")
        return redirect(url_for("tailoring.review_session", session_id=session.id)), 400

    if request.is_json:
        return jsonify(
            {
                "status": "ok",
                "suggestion_id": suggestion.id,
                "new_status": suggestion.status,
                "effective_text": suggestion.effective_text,
            }
        )
    flash(f"Suggestion marked as {suggestion.status}.", "success")
    return redirect(url_for("tailoring.review_session", session_id=session.id))


@tailoring_bp.route("/sessions/<int:session_id>/bulk", methods=["POST"])
@login_required
def bulk_decide(session_id: int):
    """Approve all or reject all suggestions in a session."""
    session = TailoringSession.query.filter_by(id=session_id, user_id=current_user.id).first_or_404()
    action = request.form.get("action", "")
    try:
        count = bulk_decide_suggestions(session, current_user.id, action)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("tailoring.review_session", session_id=session.id)), 400

    flash(f"Updated {count} suggestions to '{action}'.", "success")
    return redirect(url_for("tailoring.review_session", session_id=session.id))


@tailoring_bp.route("/sessions/<int:session_id>/apply", methods=["POST"])
@login_required
def apply_changes(session_id: int):
    """Transactionally create a new tailored Resume version from approved/edited suggestions."""
    session = TailoringSession.query.filter_by(id=session_id, user_id=current_user.id).first_or_404()
    new_title = request.form.get("new_title")
    try:
        tailored_resume = apply_approved_changes_transactionally(session, current_user, new_title)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("tailoring.review_session", session_id=session.id))

    flash(
        f"Tailored resume '{tailored_resume.title}' saved to My Resumes. Your original resume was preserved untouched.",
        "success",
    )
    return redirect(url_for("resumes.builder", resume_id=tailored_resume.id))
