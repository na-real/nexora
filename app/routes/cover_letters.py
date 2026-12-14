"""Cover Letter Studio blueprint."""

from __future__ import annotations

from flask import Blueprint, current_app, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required

from app.extensions import db, limiter
from app.models.career import CoverLetter
from app.models.job import JobDescription
from app.models.resume import Resume
from app.services.cover_letter_service import ALLOWED_TONES, create_ai_cover_letter
from app.services.document_service import generate_cover_letter_docx, generate_cover_letter_pdf
from app.services.profile_service import get_or_create_profile

cover_letters_bp = Blueprint("cover_letters", __name__, url_prefix="/cover-letters")


@cover_letters_bp.route("", methods=["GET"])
@login_required
def index():
    """Cover Letter Studio workspace."""
    letters = CoverLetter.query.filter_by(user_id=current_user.id).order_by(CoverLetter.updated_at.desc()).all()
    resumes = Resume.query.filter_by(user_id=current_user.id).order_by(Resume.updated_at.desc()).all()
    jobs = JobDescription.query.filter_by(user_id=current_user.id).order_by(JobDescription.created_at.desc()).all()
    return render_template(
        "cover_letters/index.html",
        letters=letters,
        resumes=resumes,
        jobs=jobs,
        tones=ALLOWED_TONES,
    )


@cover_letters_bp.route("/generate", methods=["POST"])
@login_required
@limiter.limit("20 per hour")
def generate():
    """Generate a personalized cover letter from verified profile, resume, and job description."""
    resume_id = request.form.get("resume_id", type=int)
    job_id = request.form.get("job_id", type=int)
    company_name = (request.form.get("company_name") or "").strip()
    job_title = (request.form.get("job_title") or "").strip()
    tone = (request.form.get("tone") or "professional").strip().lower()
    custom_title = (request.form.get("title") or "").strip()

    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first() if resume_id else None
    job = JobDescription.query.filter_by(id=job_id, user_id=current_user.id).first() if job_id else None

    if not job_title and not job:
        flash("Please specify a target job title or select an analyzed job description.", "error")
        return redirect(url_for("cover_letters.index")), 400

    cl = create_ai_cover_letter(
        user=current_user,
        company_name=company_name,
        job_title=job_title,
        tone=tone,
        resume=resume,
        job=job,
        custom_title=custom_title,
    )
    flash("Cover letter generated. You can refine and export it below.", "success")
    return redirect(url_for("cover_letters.edit_letter", letter_id=cl.id))


@cover_letters_bp.route("/<int:letter_id>", methods=["GET", "POST"])
@login_required
def edit_letter(letter_id: int):
    """View and manually edit a saved cover letter."""
    letter = CoverLetter.query.filter_by(id=letter_id, user_id=current_user.id).first_or_404()
    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        content = (request.form.get("content") or "").strip()
        save_mode = (request.form.get("save_mode") or "update").strip()
        tone = (request.form.get("tone") or letter.tone).strip().lower()
        if tone not in ALLOWED_TONES:
            tone = letter.tone

        if not content:
            flash("Cover letter content cannot be empty.", "error")
            return render_template("cover_letters/edit.html", letter=letter, tones=ALLOWED_TONES), 400

        company_name = (request.form.get("company_name") or letter.company_name).strip()[:200]
        job_title = (request.form.get("job_title") or letter.job_title).strip()[:200]

        if save_mode == "new_version":
            max_ver = (
                db.session.query(db.func.max(CoverLetter.version_number))
                .filter_by(user_id=current_user.id, job_title=job_title, company_name=company_name)
                .scalar()
                or letter.version_number
            )
            new_cl = CoverLetter(
                user_id=current_user.id,
                resume_id=letter.resume_id,
                job_description_id=letter.job_description_id,
                title=(title or letter.title)[:200],
                company_name=company_name,
                job_title=job_title,
                tone=tone,
                content=content,
                version_number=max_ver + 1,
                is_demo_mode=letter.is_demo_mode,
            )
            db.session.add(new_cl)
            db.session.commit()
            flash(f"Saved as new cover letter version (v{new_cl.version_number}).", "success")
            return redirect(url_for("cover_letters.edit_letter", letter_id=new_cl.id))

        if title:
            letter.title = title[:200]
        letter.company_name = company_name
        letter.job_title = job_title
        letter.tone = tone
        letter.content = content
        db.session.commit()
        flash("Cover letter saved.", "success")
        return redirect(url_for("cover_letters.edit_letter", letter_id=letter.id))

    return render_template("cover_letters/edit.html", letter=letter, tones=ALLOWED_TONES)


@cover_letters_bp.route("/<int:letter_id>/delete", methods=["POST"])
@login_required
def delete_letter(letter_id: int):
    letter = CoverLetter.query.filter_by(id=letter_id, user_id=current_user.id).first_or_404()
    db.session.delete(letter)
    db.session.commit()
    flash("Cover letter deleted.", "success")
    return redirect(url_for("cover_letters.index"))


@cover_letters_bp.route("/<int:letter_id>/export/pdf", methods=["GET"])
@login_required
def export_pdf(letter_id: int):
    letter = CoverLetter.query.filter_by(id=letter_id, user_id=current_user.id).first_or_404()
    prof = get_or_create_profile(current_user)
    contact_line = "  |  ".join(p for p in [prof.email, prof.phone, prof.location] if p)
    path = generate_cover_letter_pdf(
        title=letter.title,
        candidate_name=prof.full_name or current_user.full_name,
        candidate_contact=contact_line,
        company_name=letter.company_name,
        job_title=letter.job_title,
        content=letter.content,
        output_dir=current_app.config["GENERATED_FOLDER"],
    )
    return send_file(str(path), as_attachment=True, download_name=f"{letter.title.replace(' ', '_')[:50]}.pdf", mimetype="application/pdf")


@cover_letters_bp.route("/<int:letter_id>/export/docx", methods=["GET"])
@login_required
def export_docx(letter_id: int):
    letter = CoverLetter.query.filter_by(id=letter_id, user_id=current_user.id).first_or_404()
    prof = get_or_create_profile(current_user)
    contact_line = "  |  ".join(p for p in [prof.email, prof.phone, prof.location] if p)
    path = generate_cover_letter_docx(
        candidate_name=prof.full_name or current_user.full_name,
        candidate_contact=contact_line,
        company_name=letter.company_name,
        job_title=letter.job_title,
        content=letter.content,
        output_dir=current_app.config["GENERATED_FOLDER"],
    )
    return send_file(
        str(path),
        as_attachment=True,
        download_name=f"{letter.title.replace(' ', '_')[:50]}.docx",
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
