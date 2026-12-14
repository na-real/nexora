"""Job Application Tracker blueprint with real database analytics."""

from __future__ import annotations

from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models.career import CoverLetter, JobApplication
from app.models.job import JobDescription
from app.models.resume import Resume

applications_bp = Blueprint("applications", __name__, url_prefix="/applications")

APPLICATION_STATUSES = (
    "interested",
    "preparing",
    "applied",
    "assessment",
    "interview",
    "offer",
    "rejected",
    "withdrawn",
)


def _parse_date(val: str | None) -> date | None:
    if not val or not val.strip():
        return None
    try:
        return date.fromisoformat(val.strip())
    except ValueError:
        return None


@applications_bp.route("", methods=["GET"])
@login_required
def index():
    """Application Tracker & pipeline analytics computed strictly from DB records."""
    status_filter = (request.args.get("status") or "").strip()
    query = JobApplication.query.filter_by(user_id=current_user.id)
    all_apps = query.order_by(JobApplication.updated_at.desc()).all()

    filtered_apps = [a for a in all_apps if a.status == status_filter] if status_filter in APPLICATION_STATUSES else all_apps

    stats = {
        "total": len(all_apps),
        "submitted": sum(1 for a in all_apps if a.status in ("applied", "assessment", "interview", "offer", "rejected")),
        "interviews": sum(1 for a in all_apps if a.status == "interview"),
        "offers": sum(1 for a in all_apps if a.status == "offer"),
        "rejected": sum(1 for a in all_apps if a.status == "rejected"),
    }

    monthly_activity: dict[str, int] = {}
    for a in all_apps:
        dt = a.applied_date or a.created_at.date()
        bucket = dt.strftime("%Y-%m")
        monthly_activity[bucket] = monthly_activity.get(bucket, 0) + 1

    resumes = Resume.query.filter_by(user_id=current_user.id).order_by(Resume.updated_at.desc()).all()
    cover_letters = CoverLetter.query.filter_by(user_id=current_user.id).order_by(CoverLetter.updated_at.desc()).all()
    jobs = JobDescription.query.filter_by(user_id=current_user.id).order_by(JobDescription.created_at.desc()).all()

    return render_template(
        "applications/index.html",
        applications=filtered_apps,
        stats=stats,
        monthly_activity=sorted(monthly_activity.items(), reverse=True),
        statuses=APPLICATION_STATUSES,
        status_filter=status_filter,
        resumes=resumes,
        cover_letters=cover_letters,
        jobs=jobs,
    )


@applications_bp.route("/create", methods=["POST"])
@login_required
def create_application():
    company = (request.form.get("company") or "").strip()
    job_title = (request.form.get("job_title") or "").strip()
    status = (request.form.get("status") or "interested").strip()
    if not company or not job_title:
        flash("Company and job title are required.", "error")
        return redirect(url_for("applications.index")), 400
    if status not in APPLICATION_STATUSES:
        status = "interested"

    resume_id = request.form.get("resume_id", type=int)
    cl_id = request.form.get("cover_letter_id", type=int)
    jd_id = request.form.get("job_description_id", type=int)

    # Verify ownership of any attached documents
    if resume_id and not Resume.query.filter_by(id=resume_id, user_id=current_user.id).first():
        resume_id = None
    if cl_id and not CoverLetter.query.filter_by(id=cl_id, user_id=current_user.id).first():
        cl_id = None
    if jd_id and not JobDescription.query.filter_by(id=jd_id, user_id=current_user.id).first():
        jd_id = None

    app_record = JobApplication(
        user_id=current_user.id,
        company=company[:200],
        job_title=job_title[:200],
        location=(request.form.get("location") or "").strip()[:150],
        job_url=(request.form.get("job_url") or "").strip()[:400],
        status=status,
        applied_date=_parse_date(request.form.get("applied_date")),
        deadline_date=_parse_date(request.form.get("deadline_date")),
        notes=(request.form.get("notes") or "").strip(),
        resume_id=resume_id,
        cover_letter_id=cl_id,
        job_description_id=jd_id,
    )
    db.session.add(app_record)
    db.session.commit()
    flash("Job application added to tracker.", "success")
    return redirect(url_for("applications.index"))


@applications_bp.route("/<int:app_id>/update", methods=["POST"])
@login_required
def update_application(app_id: int):
    record = JobApplication.query.filter_by(id=app_id, user_id=current_user.id).first_or_404()
    status = (request.form.get("status") or record.status).strip()
    if status in APPLICATION_STATUSES:
        record.status = status
    if "company" in request.form and request.form.get("company", "").strip():
        record.company = request.form["company"].strip()[:200]
    if "job_title" in request.form and request.form.get("job_title", "").strip():
        record.job_title = request.form["job_title"].strip()[:200]
    if "notes" in request.form:
        record.notes = request.form["notes"].strip()
    if "applied_date" in request.form:
        record.applied_date = _parse_date(request.form.get("applied_date"))
    if "deadline_date" in request.form:
        record.deadline_date = _parse_date(request.form.get("deadline_date"))
    if "location" in request.form:
        record.location = (request.form.get("location") or "").strip()[:150]
    if "job_url" in request.form:
        record.job_url = (request.form.get("job_url") or "").strip()[:400]
    if "resume_id" in request.form:
        rid = request.form.get("resume_id", type=int)
        record.resume_id = rid if (rid and Resume.query.filter_by(id=rid, user_id=current_user.id).first()) else None
    if "cover_letter_id" in request.form:
        cid = request.form.get("cover_letter_id", type=int)
        record.cover_letter_id = cid if (cid and CoverLetter.query.filter_by(id=cid, user_id=current_user.id).first()) else None
    db.session.commit()
    flash("Application updated.", "success")
    return redirect(url_for("applications.index"))


@applications_bp.route("/<int:app_id>/delete", methods=["POST"])
@login_required
def delete_application(app_id: int):
    record = JobApplication.query.filter_by(id=app_id, user_id=current_user.id).first_or_404()
    db.session.delete(record)
    db.session.commit()
    flash("Application removed.", "success")
    return redirect(url_for("applications.index"))
