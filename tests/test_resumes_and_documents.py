"""Profile management, Resume Builder, versioning, PDF/DOCX extraction and export tests."""

from __future__ import annotations

import io
from pathlib import Path

from app.models.resume import Resume, ResumeVersion
from app.services.document_service import extract_text_from_docx, extract_text_from_pdf
from tests.conftest import login_client


def test_profile_management_and_resume_lifecycle(client, create_user):
    user = create_user(email="builder@example.com", full_name="Sam Builder")
    login_client(client, "builder@example.com")

    # Add personal info, education, experience, project, skill
    assert client.post(
        "/profile/personal",
        data={
            "full_name": "Sam Builder",
            "email": "builder@example.com",
            "phone": "555-0100",
            "location": "Austin, TX",
            "headline": "Backend Software Engineer",
            "summary": "Python developer focused on reliable APIs.",
        },
        follow_redirects=True,
    ).status_code == 200

    assert client.post(
        "/profile/education",
        data={"institution": "State University", "degree": "B.S.", "field_of_study": "Computer Science", "graduation_date": "2024"},
        follow_redirects=True,
    ).status_code == 200

    assert client.post(
        "/profile/experience",
        data={
            "company": "CloudWorks",
            "position": "Software Engineering Intern",
            "start_date": "May 2024",
            "end_date": "Aug 2024",
            "responsibilities": "Built Flask REST endpoints\nWrote pytest integration tests",
            "technologies": "Python, Flask, PostgreSQL",
        },
        follow_redirects=True,
    ).status_code == 200

    assert client.post(
        "/profile/skill",
        data={"name": "Python", "category": "programming_language", "proficiency": "advanced"},
        follow_redirects=True,
    ).status_code == 200

    # Create resume populated from verified profile
    resp_create = client.post(
        "/resumes/create",
        data={"title": "Base SWE Resume", "template_key": "modern_minimal", "source_mode": "profile"},
        follow_redirects=True,
    )
    assert resp_create.status_code == 200
    resume = Resume.query.filter_by(user_id=user.id).first()
    assert resume is not None
    assert resume.template_key == "modern_minimal"

    # Edit via JSON save API & create version v2
    snap = resume.snapshot_dict()
    for sec in snap["sections"]:
        if sec["section_key"] == "summary":
            sec["content_json"] = {"text": "Updated summary for v2."}

    resp_save = client.post(
        f"/resumes/{resume.id}/save",
        json={
            "title": "Base SWE Resume Updated",
            "template_key": "software_engineer",
            "font_size": "small",
            "spacing": "compact",
            "sections": snap["sections"],
            "create_version": True,
            "version_label": "Manual Checkpoint v2",
        },
    )
    assert resp_save.status_code == 200
    assert resp_save.get_json()["current_version_number"] == 2

    # Restore version 1 -> creates version 3 while preserving history
    v1 = ResumeVersion.query.filter_by(resume_id=resume.id, version_number=1).first()
    resp_restore = client.post(f"/resumes/{resume.id}/versions/{v1.id}/restore", follow_redirects=True)
    assert resp_restore.status_code == 200
    assert ResumeVersion.query.filter_by(resume_id=resume.id).count() == 3

    # Duplicate resume
    resp_dup = client.post(f"/resumes/{resume.id}/duplicate", follow_redirects=True)
    assert resp_dup.status_code == 200
    assert Resume.query.filter_by(user_id=user.id).count() == 2


def test_pdf_and_docx_export_and_import_roundtrip(client, app, create_user):
    user = create_user(email="docs@example.com", full_name="Maya Docs")
    login_client(client, "docs@example.com")

    client.post(
        "/profile/personal",
        data={"full_name": "Maya Docs", "email": "docs@example.com", "summary": "Experienced Python and SQL engineer."},
    )
    client.post("/profile/skill", data={"name": "Python"})
    client.post("/profile/skill", data={"name": "SQL"})
    client.post("/resumes/create", data={"title": "Export Test Resume", "template_key": "executive_professional", "source_mode": "profile"})

    resume = Resume.query.filter_by(user_id=user.id).first()

    # Export PDF & verify magic header + PyMuPDF extraction
    pdf_resp = client.get(f"/resumes/{resume.id}/export/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.data.startswith(b"%PDF-")
    tmp_pdf = Path(app.config["UPLOAD_FOLDER"]) / "roundtrip.pdf"
    tmp_pdf.write_bytes(pdf_resp.data)
    pdf_text = extract_text_from_pdf(tmp_pdf)
    assert "Maya Docs" in pdf_text
    assert "Python" in pdf_text

    # Export DOCX & verify magic header + python-docx extraction
    docx_resp = client.get(f"/resumes/{resume.id}/export/docx")
    assert docx_resp.status_code == 200
    assert docx_resp.data.startswith(b"PK\x03\x04")
    tmp_docx = Path(app.config["UPLOAD_FOLDER"]) / "roundtrip.docx"
    tmp_docx.write_bytes(docx_resp.data)
    docx_text = extract_text_from_docx(tmp_docx)
    assert "Maya Docs" in docx_text
    assert "Python" in docx_text

    # Import both PDF and DOCX back through /resumes/import
    imp_pdf = client.post(
        "/resumes/import",
        data={"resume_file": (io.BytesIO(pdf_resp.data), "maya.pdf"), "title": "Imported PDF"},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert imp_pdf.status_code == 200

    imp_docx = client.post(
        "/resumes/import",
        data={"resume_file": (io.BytesIO(docx_resp.data), "maya.docx"), "title": "Imported DOCX"},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert imp_docx.status_code == 200
    assert Resume.query.filter_by(user_id=user.id).count() == 3


def test_resume_section_extraction_and_empty_section_omission(client, app, create_user):
    from app.services.ai_service import extract_resume_content

    sample_raw = """Jane
Doe
[Austin, TX]
[jane@example.com] | [+1 555-123-4567]
https://github.com/janedoe
Backend developer building Flask and PostgreSQL services.
Education
B.Tech in Computer Science, State Institute
Expected 2027
Skills
Python
Flask
PostgreSQL
RESTful APIs
Employment History
TaskQueue – Distributed Scheduler • Personal project
Built a Flask and Redis worker pipeline that handles 5k jobs per
minute with automatic retries.
"""
    with app.app_context():
        extracted, _ = extract_resume_content(sample_raw)
        assert extracted.full_name == "Jane Doe"
        assert extracted.location == "Austin, TX"
        assert extracted.email == "jane@example.com"
        assert len(extracted.education) == 1
        assert extracted.education[0].institution == "State Institute"
        assert "RESTful APIs" in extracted.skills
        assert len(extracted.experience) == 1
        assert "minute with automatic retries." in extracted.experience[0].responsibilities[0]

    # Empty sections (like Projects when empty) should not print headings into exported PDF
    user = create_user(email="emptysec@example.com", full_name="Jane Doe")
    login_client(client, "emptysec@example.com")
    client.post("/profile/personal", data={"full_name": "Jane Doe", "email": "emptysec@example.com", "summary": "Backend engineer."})
    client.post("/resumes/create", data={"title": "Clean Export", "template_key": "classic_professional", "source_mode": "profile"})
    resume = Resume.query.filter_by(user_id=user.id).first()
    pdf_resp = client.get(f"/resumes/{resume.id}/export/pdf")
    tmp_pdf = Path(app.config["UPLOAD_FOLDER"]) / "clean_export.pdf"
    tmp_pdf.write_bytes(pdf_resp.data)
    pdf_text = extract_text_from_pdf(tmp_pdf)
    assert "PROFESSIONAL SUMMARY" in pdf_text
    assert "WORK EXPERIENCE" not in pdf_text
    assert "PROJECTS" not in pdf_text
