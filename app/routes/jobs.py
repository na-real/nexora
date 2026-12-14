"""Job Description Analyzer blueprint."""

from __future__ import annotations

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db, limiter
from app.models.job import JobDescription
from app.models.resume import Resume
from app.services.document_service import extract_text
from app.services.job_service import create_and_analyze_job, reanalyze_job_description, update_job_analysis
from app.utils.security import validate_and_save_upload

jobs_bp = Blueprint("jobs", __name__, url_prefix="/jobs")


@jobs_bp.route("", methods=["GET"])
@login_required
def list_jobs():
    """Job Description Analyzer home + saved job descriptions."""
    jobs = JobDescription.query.filter_by(user_id=current_user.id).order_by(JobDescription.created_at.desc()).all()
    return render_template("jobs/index.html", jobs=jobs)


@jobs_bp.route("/analyze", methods=["POST"])
@login_required
@limiter.limit("25 per hour")
def analyze_job():
    """Ingest pasted text or uploaded PDF/DOCX/TXT job description and extract structured requirements."""
    title = (request.form.get("title") or "").strip()
    company = (request.form.get("company") or "").strip()
    location = (request.form.get("location") or "").strip()
    raw_text = (request.form.get("raw_text") or "").strip()
    source_type = "paste"
    original_filename = None

    file_storage = request.files.get("job_file")
    if file_storage and file_storage.filename:
        try:
            original_filename, saved_path, ext = validate_and_save_upload(
                file_storage,
                allowed_extensions=current_app.config["ALLOWED_JD_EXTENSIONS"],
                upload_dir=current_app.config["UPLOAD_FOLDER"],
                max_bytes=current_app.config["MAX_CONTENT_LENGTH"],
            )
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("jobs.list_jobs")), 400
        raw_text = extract_text(saved_path, ext)
        source_type = ext

    try:
        jd = create_and_analyze_job(
            user=current_user,
            title=title,
            company=company,
            location=location,
            raw_text=raw_text,
            source_type=source_type,
            original_filename=original_filename,
        )
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("jobs.list_jobs")), 400

    flash("Job description analyzed. Review or refine extracted requirements below.", "success")
    return redirect(url_for("jobs.view_job", job_id=jd.id))


@jobs_bp.route("/<int:job_id>", methods=["GET"])
@login_required
def view_job(job_id: int):
    """View and edit structured job analysis."""
    job = JobDescription.query.filter_by(id=job_id, user_id=current_user.id).first_or_404()
    resumes = Resume.query.filter_by(user_id=current_user.id).order_by(Resume.updated_at.desc()).all()
    return render_template("jobs/detail.html", job=job, analysis=job.analysis, resumes=resumes)


@jobs_bp.route("/<int:job_id>/reanalyze", methods=["POST"])
@login_required
@limiter.limit("25 per hour")
def reanalyze_job_route(job_id: int):
    """Update raw job text and re-run requirement extraction."""
    job = JobDescription.query.filter_by(id=job_id, user_id=current_user.id).first_or_404()
    raw_text = (request.form.get("raw_text") or "").strip()
    try:
        reanalyze_job_description(job, raw_text)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("jobs.view_job", job_id=job.id)), 400
    flash("Job description re-analyzed successfully.", "success")
    return redirect(url_for("jobs.view_job", job_id=job.id))


@jobs_bp.route("/<int:job_id>/analysis", methods=["POST"])
@login_required
def update_analysis_route(job_id: int):
    """Persist user edits to extracted job requirements."""
    job = JobDescription.query.filter_by(id=job_id, user_id=current_user.id).first_or_404()
    if not job.analysis:
        flash("Analysis record not found.", "error")
        return redirect(url_for("jobs.view_job", job_id=job.id)), 404

    payload = {
        "extracted_title": request.form.get("extracted_title", ""),
        "extracted_company": request.form.get("extracted_company", ""),
        "required_skills": request.form.get("required_skills", ""),
        "preferred_skills": request.form.get("preferred_skills", ""),
        "technical_skills": request.form.get("technical_skills", ""),
        "soft_skills": request.form.get("soft_skills", ""),
        "tools_technologies": request.form.get("tools_technologies", ""),
        "certifications": request.form.get("certifications", ""),
        "important_keywords": request.form.get("important_keywords", ""),
        "responsibilities": request.form.get("responsibilities", ""),
        "required_experience": request.form.get("required_experience", ""),
        "education_requirements": request.form.get("education_requirements", ""),
    }
    update_job_analysis(job.analysis, payload)
    flash("Job requirement analysis updated.", "success")
    return redirect(url_for("jobs.view_job", job_id=job.id))


@jobs_bp.route("/<int:job_id>/delete", methods=["POST"])
@login_required
def delete_job(job_id: int):
    job = JobDescription.query.filter_by(id=job_id, user_id=current_user.id).first_or_404()
    db.session.delete(job)
    db.session.commit()
    flash("Job description deleted.", "success")
    return redirect(url_for("jobs.list_jobs"))
