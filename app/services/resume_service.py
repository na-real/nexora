"""Resume creation, section management, import hydration, and version control service."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.extensions import db
from app.models.resume import Resume, ResumeSection, ResumeVersion
from app.models.user import User
from app.services.profile_service import serialize_user_profile


DEFAULT_SECTION_ORDER = [
    ("contact", "Contact Information"),
    ("summary", "Professional Summary"),
    ("education", "Education"),
    ("experience", "Work Experience"),
    ("projects", "Projects"),
    ("skills", "Technical & Professional Skills"),
    ("certifications", "Certifications"),
    ("achievements", "Achievements & Awards"),
    ("publications", "Publications"),
    ("volunteering", "Volunteer Experience"),
    ("additional", "Additional Information"),
]


def build_sections_from_profile(user: User) -> list[dict[str, Any]]:
    """Build initial structured resume sections strictly from the user's verified profile."""
    pdata = serialize_user_profile(user)
    prof = pdata["profile"]

    skill_groups: dict[str, list[str]] = defaultdict(list)
    skill_items: list[str] = []
    for sk in pdata["skills"]:
        if sk.get("is_confirmed", True):
            cat = sk.get("category") or "technical"
            skill_groups[cat].append(sk["name"])
            skill_items.append(sk["name"])

    achievements = [a for a in pdata["additional_items"] if a["item_type"] in ("award", "extracurricular")]
    publications = [a for a in pdata["additional_items"] if a["item_type"] == "publication"]
    volunteering = [a for a in pdata["additional_items"] if a["item_type"] == "volunteering"]

    sections_map = {
        "contact": prof,
        "summary": {"text": prof.get("summary", "")},
        "education": {"items": pdata["educations"]},
        "experience": {"items": pdata["experiences"]},
        "projects": {"items": pdata["projects"]},
        "skills": {"groups": dict(skill_groups), "items": skill_items},
        "certifications": {"items": pdata["certifications"]},
        "achievements": {"items": achievements},
        "publications": {"items": publications},
        "volunteering": {"items": volunteering},
        "additional": {"text": ""},
    }

    built: list[dict[str, Any]] = []
    for idx, (sec_key, sec_title) in enumerate(DEFAULT_SECTION_ORDER):
        content = sections_map[sec_key]
        is_visible = sec_key in ("contact", "summary", "education", "experience", "projects", "skills")
        if sec_key == "certifications" and pdata["certifications"]:
            is_visible = True
        if sec_key == "achievements" and achievements:
            is_visible = True
        if sec_key == "publications" and publications:
            is_visible = True
        if sec_key == "volunteering" and volunteering:
            is_visible = True
        built.append(
            {
                "section_key": sec_key,
                "title": sec_title,
                "content_json": content,
                "display_order": idx,
                "is_visible": is_visible,
            }
        )
    return built


def create_resume(
    user: User,
    title: str,
    template_key: str = "classic_professional",
    populate_from_profile: bool = True,
    source_type: str = "scratch",
    custom_sections: list[dict[str, Any]] | None = None,
    uploaded_file_path: str | None = None,
) -> Resume:
    """Create a new Resume, its ResumeSections, and its initial Version 1 snapshot."""
    resume = Resume(
        user_id=user.id,
        title=title.strip() or "Untitled Resume",
        template_key=template_key,
        source_type=source_type,
        current_version_number=1,
        uploaded_file_path=uploaded_file_path,
    )
    db.session.add(resume)
    db.session.flush()

    if custom_sections is not None:
        section_specs = custom_sections
    elif populate_from_profile:
        section_specs = build_sections_from_profile(user)
    else:
        prof = serialize_user_profile(user)["profile"]
        section_specs = [
            {
                "section_key": key,
                "title": label,
                "content_json": (prof if key == "contact" else ({"text": ""} if key in ("summary", "additional") else {"items": []})),
                "display_order": idx,
                "is_visible": key in ("contact", "summary", "education", "experience", "projects", "skills"),
            }
            for idx, (key, label) in enumerate(DEFAULT_SECTION_ORDER)
        ]

    for spec in section_specs:
        sec = ResumeSection(
            resume_id=resume.id,
            section_key=spec["section_key"],
            title=spec["title"],
            content_json=spec.get("content_json", {}),
            display_order=spec.get("display_order", 0),
            is_visible=spec.get("is_visible", True),
        )
        db.session.add(sec)

    db.session.flush()
    db.session.refresh(resume)

    v1 = ResumeVersion(
        resume_id=resume.id,
        version_number=1,
        label="Initial Version",
        source="original",
        change_summary="Created initial resume.",
        snapshot_json=resume.snapshot_dict(),
    )
    db.session.add(v1)
    db.session.commit()
    return resume


def create_resume_from_extracted(
    user: User,
    title: str,
    extracted: dict[str, Any],
    uploaded_file_path: str,
    template_key: str = "classic_professional",
) -> Resume:
    """Create an editable resume populated from extracted PDF/DOCX content."""
    contact = {
        "full_name": extracted.get("full_name") or user.full_name,
        "email": extracted.get("email") or user.email,
        "phone": extracted.get("phone", ""),
        "location": extracted.get("location", ""),
        "headline": "",
        "summary": extracted.get("summary", ""),
        "linkedin_url": extracted.get("linkedin_url", ""),
        "github_url": extracted.get("github_url", ""),
        "portfolio_url": extracted.get("portfolio_url", ""),
    }

    exp_items = []
    for item in extracted.get("experience", []):
        exp_items.append(
            {
                "company": item.get("company", ""),
                "position": item.get("position", ""),
                "location": item.get("location", ""),
                "start_date": item.get("start_date", ""),
                "end_date": item.get("end_date", ""),
                "responsibilities": "\n".join(item.get("responsibilities", [])),
                "achievements": "",
                "technologies": ", ".join(item.get("technologies", [])),
            }
        )

    proj_items = []
    for item in extracted.get("projects", []):
        proj_items.append(
            {
                "title": item.get("title", ""),
                "description": item.get("description", ""),
                "technologies": ", ".join(item.get("technologies", [])),
                "responsibilities": item.get("description", ""),
                "outcomes": item.get("outcomes", ""),
                "github_url": item.get("github_url", ""),
                "demo_url": "",
            }
        )

    sections_data = {
        "contact": contact,
        "summary": {"text": extracted.get("summary", "")},
        "education": {"items": extracted.get("education", [])},
        "experience": {"items": exp_items},
        "projects": {"items": proj_items},
        "skills": {"groups": {}, "items": extracted.get("skills", [])},
        "certifications": {"items": [{"name": c, "issuer": "", "issue_date": ""} for c in extracted.get("certifications", [])]},
        "achievements": {"items": extracted.get("achievements", [])},
        "publications": {"items": []},
        "volunteering": {"items": []},
        "additional": {"text": ""},
    }

    specs = []
    for idx, (key, label) in enumerate(DEFAULT_SECTION_ORDER):
        specs.append(
            {
                "section_key": key,
                "title": label,
                "content_json": sections_data[key],
                "display_order": idx,
                "is_visible": key in ("contact", "summary", "education", "experience", "projects", "skills")
                or bool(sections_data[key].get("items")),
            }
        )

    return create_resume(
        user=user,
        title=title,
        template_key=template_key,
        populate_from_profile=False,
        source_type="imported",
        custom_sections=specs,
        uploaded_file_path=uploaded_file_path,
    )


def save_resume_version(
    resume: Resume,
    label: str = "",
    source: str = "manual",
    change_summary: str = "Saved changes.",
) -> ResumeVersion:
    """Record a new immutable version snapshot on the resume."""
    next_num = (resume.current_version_number or 0) + 1
    resume.current_version_number = next_num
    version = ResumeVersion(
        resume_id=resume.id,
        version_number=next_num,
        label=label or f"Version {next_num}",
        source=source,
        change_summary=change_summary,
        snapshot_json=resume.snapshot_dict(),
    )
    db.session.add(version)
    db.session.commit()
    return version


def apply_snapshot_to_resume(resume: Resume, snapshot: dict[str, Any], create_version: bool = True, version_label: str = "", source: str = "restored") -> None:
    """Apply a stored snapshot onto a resume's metadata and sections."""
    resume.title = snapshot.get("title", resume.title)
    resume.template_key = snapshot.get("template_key", resume.template_key)
    resume.font_size = snapshot.get("font_size", resume.font_size)
    resume.spacing = snapshot.get("spacing", resume.spacing)

    ResumeSection.query.filter_by(resume_id=resume.id).delete()
    db.session.flush()

    for idx, sec_data in enumerate(snapshot.get("sections", [])):
        sec = ResumeSection(
            resume_id=resume.id,
            section_key=sec_data["section_key"],
            title=sec_data["title"],
            content_json=sec_data.get("content_json", {}),
            display_order=sec_data.get("display_order", idx),
            is_visible=sec_data.get("is_visible", True),
        )
        db.session.add(sec)

    db.session.flush()
    db.session.refresh(resume)

    if create_version:
        next_num = (resume.current_version_number or 0) + 1
        resume.current_version_number = next_num
        version = ResumeVersion(
            resume_id=resume.id,
            version_number=next_num,
            label=version_label or f"Restored v{next_num}",
            source=source,
            change_summary=f"Restored snapshot as version {next_num}.",
            snapshot_json=resume.snapshot_dict(),
        )
        db.session.add(version)

    db.session.commit()


def duplicate_resume(original: Resume, new_title: str | None = None) -> Resume:
    """Create an independent copy of an existing resume."""
    snap = original.snapshot_dict()
    copy_title = new_title.strip() if new_title else f"{original.title} (Copy)"
    copy_resume = Resume(
        user_id=original.user_id,
        title=copy_title,
        template_key=original.template_key,
        font_size=original.font_size,
        spacing=original.spacing,
        source_type="duplicated",
        parent_resume_id=original.id,
        current_version_number=1,
    )
    db.session.add(copy_resume)
    db.session.flush()

    for idx, sec_data in enumerate(snap.get("sections", [])):
        db.session.add(
            ResumeSection(
                resume_id=copy_resume.id,
                section_key=sec_data["section_key"],
                title=sec_data["title"],
                content_json=sec_data.get("content_json", {}),
                display_order=sec_data.get("display_order", idx),
                is_visible=sec_data.get("is_visible", True),
            )
        )
    db.session.flush()
    db.session.refresh(copy_resume)
    db.session.add(
        ResumeVersion(
            resume_id=copy_resume.id,
            version_number=1,
            label="Duplicated Initial Version",
            source="original",
            change_summary=f"Duplicated from '{original.title}'.",
            snapshot_json=copy_resume.snapshot_dict(),
        )
    )
    db.session.commit()
    return copy_resume
