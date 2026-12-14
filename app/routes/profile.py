"""Comprehensive career profile management blueprint."""

from __future__ import annotations

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models.user import (
    AdditionalItem,
    Certification,
    Education,
    Experience,
    Project,
    Skill,
)
from app.services.profile_service import get_or_create_profile, reorder_user_records

profile_bp = Blueprint("profile", __name__, url_prefix="/profile")


@profile_bp.route("", methods=["GET"])
@login_required
def view_profile():
    """Render the career profile management workspace."""
    profile = get_or_create_profile(current_user)
    return render_template(
        "profile.html",
        profile=profile,
        educations=current_user.educations,
        experiences=current_user.experiences,
        projects=current_user.projects,
        skills=current_user.skills,
        certifications=current_user.certifications,
        additional_items=current_user.additional_items,
        completion=current_user.profile_completion_percentage(),
    )


@profile_bp.route("/personal", methods=["POST"])
@login_required
def update_personal():
    """Update personal contact details and summary."""
    profile = get_or_create_profile(current_user)
    full_name = (request.form.get("full_name") or "").strip()
    if full_name:
        profile.full_name = full_name[:150]
        current_user.full_name = full_name[:150]
    profile.email = (request.form.get("email") or current_user.email).strip()[:255]
    profile.phone = (request.form.get("phone") or "").strip()[:40]
    profile.location = (request.form.get("location") or "").strip()[:150]
    profile.headline = (request.form.get("headline") or "").strip()[:200]
    profile.summary = (request.form.get("summary") or "").strip()
    profile.linkedin_url = (request.form.get("linkedin_url") or "").strip()[:300]
    profile.github_url = (request.form.get("github_url") or "").strip()[:300]
    profile.portfolio_url = (request.form.get("portfolio_url") or "").strip()[:300]
    db.session.commit()
    flash("Personal information saved.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/education", methods=["POST"])
@login_required
def add_education():
    institution = (request.form.get("institution") or "").strip()
    degree = (request.form.get("degree") or "").strip()
    if not institution or not degree:
        flash("Institution and degree are required.", "error")
        return redirect(url_for("profile.view_profile"))

    edu = Education(
        user_id=current_user.id,
        institution=institution[:200],
        degree=degree[:150],
        field_of_study=(request.form.get("field_of_study") or "").strip()[:150],
        start_date=(request.form.get("start_date") or "").strip()[:40],
        graduation_date=(request.form.get("graduation_date") or "").strip()[:40],
        gpa=(request.form.get("gpa") or "").strip()[:30],
        coursework=(request.form.get("coursework") or "").strip(),
        display_order=len(current_user.educations),
    )
    db.session.add(edu)
    db.session.commit()
    flash("Education entry added.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/education/<int:item_id>/edit", methods=["POST"])
@login_required
def edit_education(item_id: int):
    edu = Education.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    institution = (request.form.get("institution") or "").strip()
    degree = (request.form.get("degree") or "").strip()
    if not institution or not degree:
        flash("Institution and degree are required.", "error")
        return redirect(url_for("profile.view_profile"))
    edu.institution = institution[:200]
    edu.degree = degree[:150]
    edu.field_of_study = (request.form.get("field_of_study") or "").strip()[:150]
    edu.start_date = (request.form.get("start_date") or "").strip()[:40]
    edu.graduation_date = (request.form.get("graduation_date") or "").strip()[:40]
    edu.gpa = (request.form.get("gpa") or "").strip()[:30]
    edu.coursework = (request.form.get("coursework") or "").strip()
    db.session.commit()
    flash("Education entry updated.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/education/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_education(item_id: int):
    edu = Education.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    db.session.delete(edu)
    db.session.commit()
    flash("Education entry removed.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/experience", methods=["POST"])
@login_required
def add_experience():
    company = (request.form.get("company") or "").strip()
    position = (request.form.get("position") or "").strip()
    if not company or not position:
        flash("Company and position are required.", "error")
        return redirect(url_for("profile.view_profile"))

    is_current = bool(request.form.get("is_current"))
    exp = Experience(
        user_id=current_user.id,
        company=company[:200],
        position=position[:150],
        location=(request.form.get("location") or "").strip()[:120],
        start_date=(request.form.get("start_date") or "").strip()[:40],
        end_date="Present" if is_current else (request.form.get("end_date") or "").strip()[:40],
        is_current=is_current,
        responsibilities=(request.form.get("responsibilities") or "").strip(),
        achievements=(request.form.get("achievements") or "").strip(),
        technologies=(request.form.get("technologies") or "").strip()[:400],
        display_order=len(current_user.experiences),
    )
    db.session.add(exp)
    db.session.commit()
    flash("Experience entry added.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/experience/<int:item_id>/edit", methods=["POST"])
@login_required
def edit_experience(item_id: int):
    exp = Experience.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    company = (request.form.get("company") or "").strip()
    position = (request.form.get("position") or "").strip()
    if not company or not position:
        flash("Company and position are required.", "error")
        return redirect(url_for("profile.view_profile"))
    is_current = bool(request.form.get("is_current"))
    exp.company = company[:200]
    exp.position = position[:150]
    exp.location = (request.form.get("location") or "").strip()[:120]
    exp.start_date = (request.form.get("start_date") or "").strip()[:40]
    exp.end_date = "Present" if is_current else (request.form.get("end_date") or "").strip()[:40]
    exp.is_current = is_current
    exp.responsibilities = (request.form.get("responsibilities") or "").strip()
    exp.achievements = (request.form.get("achievements") or "").strip()
    exp.technologies = (request.form.get("technologies") or "").strip()[:400]
    db.session.commit()
    flash("Experience entry updated.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/experience/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_experience(item_id: int):
    exp = Experience.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    db.session.delete(exp)
    db.session.commit()
    flash("Experience entry removed.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/project", methods=["POST"])
@login_required
def add_project():
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Project title is required.", "error")
        return redirect(url_for("profile.view_profile"))

    proj = Project(
        user_id=current_user.id,
        title=title[:200],
        description=(request.form.get("description") or "").strip(),
        technologies=(request.form.get("technologies") or "").strip()[:400],
        responsibilities=(request.form.get("responsibilities") or "").strip(),
        outcomes=(request.form.get("outcomes") or "").strip(),
        github_url=(request.form.get("github_url") or "").strip()[:300],
        demo_url=(request.form.get("demo_url") or "").strip()[:300],
        display_order=len(current_user.projects),
    )
    db.session.add(proj)
    db.session.commit()
    flash("Project added.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/project/<int:item_id>/edit", methods=["POST"])
@login_required
def edit_project(item_id: int):
    proj = Project.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Project title is required.", "error")
        return redirect(url_for("profile.view_profile"))
    proj.title = title[:200]
    proj.description = (request.form.get("description") or "").strip()
    proj.technologies = (request.form.get("technologies") or "").strip()[:400]
    proj.responsibilities = (request.form.get("responsibilities") or "").strip()
    proj.outcomes = (request.form.get("outcomes") or "").strip()
    proj.github_url = (request.form.get("github_url") or "").strip()[:300]
    proj.demo_url = (request.form.get("demo_url") or "").strip()[:300]
    db.session.commit()
    flash("Project updated.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/project/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_project(item_id: int):
    proj = Project.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    db.session.delete(proj)
    db.session.commit()
    flash("Project removed.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/skill", methods=["POST"])
@login_required
def add_skill():
    name = (request.form.get("name") or "").strip()
    if not name:
        flash("Skill name is required.", "error")
        return redirect(url_for("profile.view_profile"))

    existing = Skill.query.filter(
        Skill.user_id == current_user.id,
        db.func.lower(Skill.name) == name.lower(),
    ).first()
    if existing:
        existing.category = (request.form.get("category") or existing.category).strip()[:50]
        existing.proficiency = (request.form.get("proficiency") or existing.proficiency).strip()[:40]
        existing.is_confirmed = True
        db.session.commit()
        flash(f"Updated skill '{existing.name}'.", "success")
        return redirect(url_for("profile.view_profile"))

    sk = Skill(
        user_id=current_user.id,
        name=name[:100],
        category=(request.form.get("category") or "technical").strip()[:50],
        proficiency=(request.form.get("proficiency") or "intermediate").strip()[:40],
        is_confirmed=True,
        supporting_evidence=(request.form.get("supporting_evidence") or "").strip(),
        display_order=len(current_user.skills),
    )
    db.session.add(sk)
    db.session.commit()
    flash("Skill added to verified profile.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/skill/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_skill(item_id: int):
    sk = Skill.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    db.session.delete(sk)
    db.session.commit()
    flash("Skill removed.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/certification", methods=["POST"])
@login_required
def add_certification():
    name = (request.form.get("name") or "").strip()
    if not name:
        flash("Certification name is required.", "error")
        return redirect(url_for("profile.view_profile"))

    cert = Certification(
        user_id=current_user.id,
        name=name[:200],
        issuer=(request.form.get("issuer") or "").strip()[:200],
        issue_date=(request.form.get("issue_date") or "").strip()[:40],
        credential_id=(request.form.get("credential_id") or "").strip()[:120],
        credential_url=(request.form.get("credential_url") or "").strip()[:300],
        display_order=len(current_user.certifications),
    )
    db.session.add(cert)
    db.session.commit()
    flash("Certification added.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/certification/<int:item_id>/edit", methods=["POST"])
@login_required
def edit_certification(item_id: int):
    cert = Certification.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    name = (request.form.get("name") or "").strip()
    if not name:
        flash("Certification name is required.", "error")
        return redirect(url_for("profile.view_profile"))
    cert.name = name[:200]
    cert.issuer = (request.form.get("issuer") or "").strip()[:200]
    cert.issue_date = (request.form.get("issue_date") or "").strip()[:40]
    cert.credential_id = (request.form.get("credential_id") or "").strip()[:120]
    cert.credential_url = (request.form.get("credential_url") or "").strip()[:300]
    db.session.commit()
    flash("Certification updated.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/certification/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_certification(item_id: int):
    cert = Certification.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    db.session.delete(cert)
    db.session.commit()
    flash("Certification removed.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/additional", methods=["POST"])
@login_required
def add_additional():
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Title is required.", "error")
        return redirect(url_for("profile.view_profile"))

    item = AdditionalItem(
        user_id=current_user.id,
        item_type=(request.form.get("item_type") or "award").strip()[:40],
        title=title[:200],
        organization=(request.form.get("organization") or "").strip()[:200],
        date_label=(request.form.get("date_label") or "").strip()[:60],
        description=(request.form.get("description") or "").strip(),
        link=(request.form.get("link") or "").strip()[:300],
        display_order=len(current_user.additional_items),
    )
    db.session.add(item)
    db.session.commit()
    flash("Additional profile entry added.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/additional/<int:item_id>/edit", methods=["POST"])
@login_required
def edit_additional(item_id: int):
    item = AdditionalItem.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Title is required.", "error")
        return redirect(url_for("profile.view_profile"))
    item.item_type = (request.form.get("item_type") or item.item_type).strip()[:40]
    item.title = title[:200]
    item.organization = (request.form.get("organization") or "").strip()[:200]
    item.date_label = (request.form.get("date_label") or "").strip()[:60]
    item.description = (request.form.get("description") or "").strip()
    item.link = (request.form.get("link") or "").strip()[:300]
    db.session.commit()
    flash("Profile entry updated.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/additional/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_additional(item_id: int):
    item = AdditionalItem.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    db.session.delete(item)
    db.session.commit()
    flash("Entry removed.", "success")
    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/reorder/<entity>", methods=["POST"])
@login_required
def reorder_items(entity: str):
    """Persist display_order for profile items via JSON API."""
    model_map = {
        "education": Education,
        "experience": Experience,
        "project": Project,
        "skill": Skill,
        "certification": Certification,
        "additional": AdditionalItem,
    }
    model_cls = model_map.get(entity)
    if not model_cls:
        return jsonify({"error": "Unknown profile entity."}), 400
    payload = request.get_json(silent=True) or {}
    ids = payload.get("ordered_ids", [])
    if not isinstance(ids, list):
        return jsonify({"error": "ordered_ids must be a list."}), 400
    reorder_user_records(model_cls, current_user.id, [int(x) for x in ids])
    return jsonify({"status": "ok"})


@profile_bp.route("/move/<entity>/<int:item_id>/<direction>", methods=["POST"])
@login_required
def move_item(entity: str, item_id: int, direction: str):
    """Move a profile record up or down in display_order."""
    model_map = {
        "education": Education,
        "experience": Experience,
        "project": Project,
        "skill": Skill,
        "certification": Certification,
        "additional": AdditionalItem,
    }
    model_cls = model_map.get(entity)
    if not model_cls or direction not in ("up", "down"):
        flash("Invalid reorder request.", "error")
        return redirect(url_for("profile.view_profile")), 400

    items = model_cls.query.filter_by(user_id=current_user.id).order_by(model_cls.display_order, model_cls.id).all()
    ids = [i.id for i in items]
    if item_id not in ids:
        flash("Item not found.", "error")
        return redirect(url_for("profile.view_profile")), 404

    idx = ids.index(item_id)
    target = idx - 1 if direction == "up" else idx + 1
    if 0 <= target < len(ids):
        ids[idx], ids[target] = ids[target], ids[idx]
        reorder_user_records(model_cls, current_user.id, ids)
    return redirect(url_for("profile.view_profile"))
