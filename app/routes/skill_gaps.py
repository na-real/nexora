"""Skill Gap Analyzer and Learning Roadmap blueprint."""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db, limiter
from app.models.career import LearningProgress, SkillGap
from app.models.job import JobDescription
from app.services.skill_gap_service import analyze_skill_gaps_for_job, confirm_skill_into_profile

skill_gaps_bp = Blueprint("skill_gaps", __name__, url_prefix="/skill-gaps")

ALLOWED_LEARNING_STATUSES = ("not_started", "learning", "practicing", "completed")


@skill_gaps_bp.route("", methods=["GET"])
@login_required
def index():
    """Skill Gap Analyzer dashboard & personal learning roadmap."""
    jobs = JobDescription.query.filter_by(user_id=current_user.id).order_by(JobDescription.created_at.desc()).all()
    reports = SkillGap.query.filter_by(user_id=current_user.id).order_by(SkillGap.created_at.desc()).all()
    roadmap = LearningProgress.query.filter_by(user_id=current_user.id).order_by(LearningProgress.priority, LearningProgress.updated_at.desc()).all()
    return render_template(
        "skill_gaps/index.html",
        jobs=jobs,
        reports=reports,
        active_report=reports[0] if reports else None,
        roadmap=roadmap,
        statuses=ALLOWED_LEARNING_STATUSES,
    )


@skill_gaps_bp.route("/analyze", methods=["POST"])
@login_required
@limiter.limit("30 per hour")
def analyze():
    """Run skill gap analysis against a selected job description."""
    job_id = request.form.get("job_id", type=int)
    job = JobDescription.query.filter_by(id=job_id, user_id=current_user.id).first_or_404()
    report = analyze_skill_gaps_for_job(current_user, job)
    flash(f"Skill gap analysis completed for '{job.title}'.", "success")
    return redirect(url_for("skill_gaps.view_report", report_id=report.id))


@skill_gaps_bp.route("/reports/<int:report_id>", methods=["GET"])
@login_required
def view_report(report_id: int):
    report = SkillGap.query.filter_by(id=report_id, user_id=current_user.id).first_or_404()
    jobs = JobDescription.query.filter_by(user_id=current_user.id).order_by(JobDescription.created_at.desc()).all()
    reports = SkillGap.query.filter_by(user_id=current_user.id).order_by(SkillGap.created_at.desc()).all()
    roadmap = LearningProgress.query.filter_by(user_id=current_user.id).order_by(LearningProgress.priority, LearningProgress.updated_at.desc()).all()
    return render_template(
        "skill_gaps/index.html",
        jobs=jobs,
        reports=reports,
        active_report=report,
        roadmap=roadmap,
        statuses=ALLOWED_LEARNING_STATUSES,
    )


@skill_gaps_bp.route("/learning/<int:item_id>/status", methods=["POST"])
@login_required
def update_learning_status(item_id: int):
    """Update learning roadmap status without auto-adding to verified profile."""
    item = LearningProgress.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    new_status = (request.form.get("status") or "").strip()
    if new_status not in ALLOWED_LEARNING_STATUSES:
        flash("Invalid learning progress status.", "error")
        return redirect(url_for("skill_gaps.index")), 400
    item.status = new_status
    if "notes" in request.form:
        item.notes = (request.form.get("notes") or "").strip()
    db.session.commit()
    flash(f"Updated '{item.skill_name}' learning status to {new_status.replace('_', ' ')}.", "success")
    return redirect(url_for("skill_gaps.index"))


@skill_gaps_bp.route("/confirm-skill", methods=["POST"])
@login_required
def confirm_skill():
    """Promote a skill into the verified user profile ONLY after explicit user confirmation."""
    skill_name = (request.form.get("skill_name") or "").strip()
    proficiency = (request.form.get("proficiency") or "intermediate").strip()
    evidence = (request.form.get("supporting_evidence") or "").strip()
    try:
        sk = confirm_skill_into_profile(
            current_user,
            skill_name=skill_name,
            proficiency=proficiency,
            supporting_evidence=evidence,
        )
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("skill_gaps.index")), 400

    flash(f"Confirmed '{sk.name}' as a verified skill in your profile.", "success")
    return redirect(url_for("skill_gaps.index"))
