"""ATS Resume Compatibility Analyzer blueprint."""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import limiter
from app.models.career import ATSAnalysis
from app.models.job import JobDescription
from app.models.resume import Resume
from app.services.ats_service import run_ats_analysis

ats_bp = Blueprint("ats", __name__, url_prefix="/ats")


@ats_bp.route("", methods=["GET"])
@login_required
def index():
    """ATS Analyzer dashboard and past estimated reports."""
    resumes = Resume.query.filter_by(user_id=current_user.id).order_by(Resume.updated_at.desc()).all()
    jobs = JobDescription.query.filter_by(user_id=current_user.id).order_by(JobDescription.created_at.desc()).all()
    analyses = ATSAnalysis.query.filter_by(user_id=current_user.id).order_by(ATSAnalysis.created_at.desc()).all()
    return render_template("ats/index.html", resumes=resumes, jobs=jobs, analyses=analyses, active_report=analyses[0] if analyses else None)


@ats_bp.route("/analyze", methods=["POST"])
@login_required
@limiter.limit("30 per hour")
def analyze():
    """Run deterministic + AI-assisted ATS compatibility evaluation."""
    resume_id = request.form.get("resume_id", type=int)
    job_id = request.form.get("job_id", type=int)

    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()
    job = JobDescription.query.filter_by(id=job_id, user_id=current_user.id).first() if job_id else None

    report = run_ats_analysis(current_user, resume, job)
    flash(f"Estimated ATS score calculated: {report.overall_score}/100.", "success")
    return redirect(url_for("ats.view_report", report_id=report.id))


@ats_bp.route("/reports/<int:report_id>", methods=["GET"])
@login_required
def view_report(report_id: int):
    """View a specific ATS analysis report."""
    report = ATSAnalysis.query.filter_by(id=report_id, user_id=current_user.id).first_or_404()
    resumes = Resume.query.filter_by(user_id=current_user.id).order_by(Resume.updated_at.desc()).all()
    jobs = JobDescription.query.filter_by(user_id=current_user.id).order_by(JobDescription.created_at.desc()).all()
    analyses = ATSAnalysis.query.filter_by(user_id=current_user.id).order_by(ATSAnalysis.created_at.desc()).all()
    return render_template("ats/index.html", resumes=resumes, jobs=jobs, analyses=analyses, active_report=report)
