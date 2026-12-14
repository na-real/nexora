"""Resume Builder, My Resumes, PDF/DOCX import & export, and version management blueprint."""

from __future__ import annotations

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user, login_required

from app.extensions import db, limiter
from app.models.resume import Resume, ResumeSection, ResumeVersion
from app.services.ai_service import extract_resume_content
from app.services.document_service import (
    TEMPLATE_STYLES,
    extract_text,
    generate_resume_docx,
    generate_resume_pdf,
)
from app.services.resume_service import (
    apply_snapshot_to_resume,
    build_sections_from_profile,
    create_resume,
    create_resume_from_extracted,
    duplicate_resume,
    save_resume_version,
)
from app.utils.security import validate_and_save_upload

resumes_bp = Blueprint("resumes", __name__, url_prefix="/resumes")


@resumes_bp.route("", methods=["GET"])
@login_required
def list_resumes():
    """My Resumes library showing original, tailored, and imported resumes."""
    resumes = Resume.query.filter_by(user_id=current_user.id).order_by(Resume.updated_at.desc()).all()
    return render_template("resumes/list.html", resumes=resumes, templates=TEMPLATE_STYLES)


@resumes_bp.route("/create", methods=["POST"])
@login_required
def create_new_resume():
    """Create a resume from verified profile or blank scratch."""
    title = (request.form.get("title") or "My Career Resume").strip()
    template_key = request.form.get("template_key") or "classic_professional"
    if template_key not in TEMPLATE_STYLES:
        template_key = "classic_professional"
    populate = request.form.get("source_mode", "profile") == "profile"

    resume = create_resume(
        user=current_user,
        title=title,
        template_key=template_key,
        populate_from_profile=populate,
        source_type="scratch",
    )
    flash("Resume created.", "success")
    return redirect(url_for("resumes.builder", resume_id=resume.id))


@resumes_bp.route("/import", methods=["POST"])
@login_required
@limiter.limit("15 per hour")
def import_resume():
    """Upload PDF/DOCX resume, validate safely, extract structured content, and open in editor."""
    file_storage = request.files.get("resume_file")
    try:
        original_name, saved_path, ext = validate_and_save_upload(
            file_storage,
            allowed_extensions=current_app.config["ALLOWED_RESUME_EXTENSIONS"],
            upload_dir=current_app.config["UPLOAD_FOLDER"],
            max_bytes=current_app.config["MAX_CONTENT_LENGTH"],
        )
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("resumes.list_resumes")), 400

    raw_text = extract_text(saved_path, ext)
    if not raw_text:
        flash("Could not extract readable text from the uploaded document.", "error")
        return redirect(url_for("resumes.list_resumes")), 400

    extracted_schema, demo_mode = extract_resume_content(raw_text)
    title = (request.form.get("title") or original_name.rsplit(".", 1)[0]).strip()[:200]
    template_key = request.form.get("template_key") or "classic_professional"
    if template_key not in TEMPLATE_STYLES:
        template_key = "classic_professional"

    resume = create_resume_from_extracted(
        user=current_user,
        title=title,
        extracted=extracted_schema.model_dump(),
        uploaded_file_path=str(saved_path.name),
        template_key=template_key,
    )
    mode_note = " (Demo Mode parser)" if demo_mode else ""
    flash(f"Imported '{original_name}'{mode_note}. Review and edit extracted sections below.", "success")
    return redirect(url_for("resumes.builder", resume_id=resume.id))


@resumes_bp.route("/builder", methods=["GET"])
@resumes_bp.route("/<int:resume_id>/edit", methods=["GET"])
@login_required
def builder(resume_id: int | None = None):
    """Interactive Resume Builder with live preview, template switching, and version history."""
    if resume_id is None:
        resume = Resume.query.filter_by(user_id=current_user.id).order_by(Resume.updated_at.desc()).first()
        if not resume:
            return render_template("resumes/builder_empty.html", templates=TEMPLATE_STYLES)
    else:
        resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()

    all_resumes = Resume.query.filter_by(user_id=current_user.id).order_by(Resume.updated_at.desc()).all()
    return render_template(
        "resumes/builder.html",
        resume=resume,
        snapshot=resume.snapshot_dict(),
        versions=resume.versions,
        all_resumes=all_resumes,
        templates=TEMPLATE_STYLES,
    )


@resumes_bp.route("/<int:resume_id>/save", methods=["POST"])
@login_required
def save_resume_api(resume_id: int):
    """Auto-save / manual-save endpoint updating resume style, section order, and section content."""
    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()
    payload = request.get_json(silent=True) or {}

    if "title" in payload and str(payload["title"]).strip():
        resume.title = str(payload["title"]).strip()[:200]
    if payload.get("template_key") in TEMPLATE_STYLES:
        resume.template_key = payload["template_key"]
    if payload.get("font_size") in ("small", "medium", "large"):
        resume.font_size = payload["font_size"]
    if payload.get("spacing") in ("compact", "comfortable", "spacious"):
        resume.spacing = payload["spacing"]

    sections_payload = payload.get("sections")
    if isinstance(sections_payload, list):
        by_id = {s.id: s for s in resume.sections}
        for idx, item in enumerate(sections_payload):
            sec_id = item.get("id")
            sec = by_id.get(int(sec_id)) if sec_id else None
            if sec:
                if "title" in item and str(item["title"]).strip():
                    sec.title = str(item["title"]).strip()[:120]
                if "content_json" in item and isinstance(item["content_json"], dict):
                    sec.content_json = item["content_json"]
                if "is_visible" in item:
                    sec.is_visible = bool(item["is_visible"])
                sec.display_order = int(item.get("display_order", idx))
            elif item.get("section_key") and item.get("title"):
                new_sec = ResumeSection(
                    resume_id=resume.id,
                    section_key=str(item["section_key"])[:60],
                    title=str(item["title"])[:120],
                    content_json=item.get("content_json") if isinstance(item.get("content_json"), dict) else {},
                    display_order=int(item.get("display_order", idx)),
                    is_visible=bool(item.get("is_visible", True)),
                )
                db.session.add(new_sec)

    db.session.commit()
    db.session.refresh(resume)

    version_created = None
    if payload.get("create_version"):
        ver = save_resume_version(
            resume,
            label=str(payload.get("version_label") or "").strip()[:120],
            source="manual",
            change_summary=str(payload.get("change_summary") or "Manual checkpoint saved.").strip()[:300],
        )
        version_created = {"id": ver.id, "version_number": ver.version_number, "label": ver.label}

    return jsonify(
        {
            "status": "ok",
            "snapshot": resume.snapshot_dict(),
            "current_version_number": resume.current_version_number,
            "version_created": version_created,
        }
    )


@resumes_bp.route("/<int:resume_id>/sync-profile", methods=["POST"])
@login_required
def sync_from_profile(resume_id: int):
    """Sync verified profile data into this resume while preserving previous version history."""
    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()
    fresh_sections = build_sections_from_profile(current_user)
    snap = resume.snapshot_dict()
    snap["sections"] = fresh_sections
    apply_snapshot_to_resume(
        resume,
        snap,
        create_version=True,
        version_label="Synced from Verified Profile",
        source="manual",
    )
    flash("Resume sections updated from your verified career profile (saved as new version).", "success")
    return redirect(url_for("resumes.builder", resume_id=resume.id))


@resumes_bp.route("/<int:resume_id>/rename", methods=["POST"])
@login_required
def rename_resume(resume_id: int):
    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()
    new_title = (request.form.get("title") or "").strip()
    if new_title:
        resume.title = new_title[:200]
        db.session.commit()
        flash("Resume renamed.", "success")
    return redirect(url_for("resumes.list_resumes"))


@resumes_bp.route("/<int:resume_id>/duplicate", methods=["POST"])
@login_required
def duplicate_resume_route(resume_id: int):
    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()
    copy_obj = duplicate_resume(resume)
    flash(f"Created copy '{copy_obj.title}'.", "success")
    return redirect(url_for("resumes.builder", resume_id=copy_obj.id))


@resumes_bp.route("/<int:resume_id>/delete", methods=["POST"])
@login_required
def delete_resume(resume_id: int):
    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()
    db.session.delete(resume)
    db.session.commit()
    flash("Resume deleted.", "success")
    return redirect(url_for("resumes.list_resumes"))


@resumes_bp.route("/<int:resume_id>/versions/<int:version_id>/restore", methods=["POST"])
@login_required
def restore_version(resume_id: int, version_id: int):
    """Restore a historical ResumeVersion snapshot while recording a new version entry."""
    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()
    version = ResumeVersion.query.filter_by(id=version_id, resume_id=resume.id).first_or_404()
    apply_snapshot_to_resume(
        resume,
        version.snapshot_json,
        create_version=True,
        version_label=f"Restored from v{version.version_number}",
        source="restored",
    )
    flash(f"Restored Version {version.version_number} ({version.label}).", "success")
    return redirect(url_for("resumes.builder", resume_id=resume.id))


@resumes_bp.route("/<int:resume_id>/versions/compare", methods=["GET"])
@login_required
def compare_versions(resume_id: int):
    """Compare two versions of a resume side-by-side."""
    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()
    v1_id = request.args.get("v1", type=int)
    v2_id = request.args.get("v2", type=int)
    versions = resume.versions
    v1 = ResumeVersion.query.filter_by(id=v1_id, resume_id=resume.id).first() if v1_id else (versions[-1] if versions else None)
    v2 = ResumeVersion.query.filter_by(id=v2_id, resume_id=resume.id).first() if v2_id else (versions[0] if versions else None)
    return render_template("resumes/compare_versions.html", resume=resume, versions=versions, v1=v1, v2=v2)


@resumes_bp.route("/<int:resume_id>/export/pdf", methods=["GET"])
@login_required
def export_pdf(resume_id: int):
    """Export resume as a formatted ATS-readable PDF."""
    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()
    pdf_path = generate_resume_pdf(
        resume.snapshot_dict(),
        output_dir=current_app.config["GENERATED_FOLDER"],
        filename_prefix=f"nexora_resume_{resume.id}",
    )
    safe_dl_name = f"{resume.title.replace(' ', '_')[:60]}.pdf"
    return send_file(str(pdf_path), as_attachment=True, download_name=safe_dl_name, mimetype="application/pdf")


@resumes_bp.route("/<int:resume_id>/export/docx", methods=["GET"])
@login_required
def export_docx(resume_id: int):
    """Export resume as a formatted DOCX."""
    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first_or_404()
    docx_path = generate_resume_docx(
        resume.snapshot_dict(),
        output_dir=current_app.config["GENERATED_FOLDER"],
        filename_prefix=f"nexora_resume_{resume.id}",
    )
    safe_dl_name = f"{resume.title.replace(' ', '_')[:60]}.docx"
    return send_file(
        str(docx_path),
        as_attachment=True,
        download_name=safe_dl_name,
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
