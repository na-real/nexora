"""Tests for enhanced profile editing/reordering, resume sync, JD reanalysis, multi-section tailoring, and CL versioning."""

from __future__ import annotations

from app.extensions import db
from app.models.career import CoverLetter, JobApplication, LearningProgress
from app.models.job import JobDescription
from app.models.resume import Resume, ResumeVersion
from app.models.tailoring import TailoringSession
from app.models.user import Education, Experience, Project, Skill
from app.services.tailoring_service import build_live_tailored_preview
from tests.conftest import login_client


def test_profile_edit_reorder_and_resume_sync(client, create_user):
    user = create_user(email="editprof@example.com", full_name="Edit User")
    other = create_user(email="otherprof@example.com", full_name="Other User")
    login_client(client, "editprof@example.com")

    client.post("/profile/education", data={"institution": "Alpha U", "degree": "B.S."})
    client.post("/profile/education", data={"institution": "Beta U", "degree": "M.S."})
    edus = Education.query.filter_by(user_id=user.id).order_by(Education.display_order).all()
    assert [e.institution for e in edus] == ["Alpha U", "Beta U"]

    # Edit first education
    resp_edit = client.post(
        f"/profile/education/{edus[0].id}/edit",
        data={"institution": "Alpha University", "degree": "B.S.", "gpa": "3.9"},
        follow_redirects=True,
    )
    assert resp_edit.status_code == 200
    assert db.session.get(Education, edus[0].id).institution == "Alpha University"

    # Reorder second education up
    client.post(f"/profile/move/education/{edus[1].id}/up", follow_redirects=True)
    reordered = Education.query.filter_by(user_id=user.id).order_by(Education.display_order).all()
    assert [e.institution for e in reordered] == ["Beta U", "Alpha University"]

    # Create resume, add a new project to profile, then sync-profile -> creates v2
    client.post("/resumes/create", data={"title": "Sync Test Resume", "source_mode": "profile"})
    resume = Resume.query.filter_by(user_id=user.id).first()
    client.post(
        "/profile/project",
        data={"title": "Synced Project", "technologies": "Python, Flask", "description": "Built API"},
    )
    resp_sync = client.post(f"/resumes/{resume.id}/sync-profile", follow_redirects=True)
    assert resp_sync.status_code == 200
    assert ResumeVersion.query.filter_by(resume_id=resume.id).count() == 2
    assert b"Synced Project" in resp_sync.data

    # Rename resume
    client.post(f"/resumes/{resume.id}/rename", data={"title": "Renamed Sync Resume"}, follow_redirects=True)
    db.session.refresh(resume)
    assert resume.title == "Renamed Sync Resume"

    # Cross-user isolation on profile edit/move
    client.post("/logout")
    login_client(client, "otherprof@example.com")
    assert client.post(f"/profile/education/{edus[0].id}/edit", data={"institution": "Hack", "degree": "X"}).status_code == 404
    assert client.post(f"/profile/move/education/{edus[0].id}/up").status_code == 404
    assert db.session.get(Education, edus[0].id).institution == "Alpha University"
    assert other.id != user.id


def test_jd_reanalyze_and_multisection_tailoring_with_preview_and_skill_confirmation(client, create_user):
    user = create_user(email="multi@example.com", full_name="Morgan Multi")
    login_client(client, "multi@example.com")

    client.post(
        "/profile/personal",
        data={"full_name": "Morgan Multi", "email": "multi@example.com", "summary": "Python developer."},
    )
    client.post("/profile/skill", data={"name": "Python"})
    client.post("/profile/skill", data={"name": "Flask"})
    client.post(
        "/profile/experience",
        data={
            "company": "WebCo",
            "position": "Backend Intern",
            "responsibilities": "Built REST endpoints in Flask.",
            "technologies": "Python, Flask",
        },
    )
    client.post(
        "/profile/project",
        data={
            "title": "API Gateway",
            "technologies": "Python, SQL",
            "description": "Implemented request routing service",
        },
    )
    client.post("/resumes/create", data={"title": "Multi Resume", "source_mode": "profile"})
    original = Resume.query.filter_by(user_id=user.id).first()

    # Place education above skills to test section_order suggestion too
    snap = original.snapshot_dict()
    for sec in snap["sections"]:
        if sec["section_key"] == "education":
            sec["display_order"] = 1
        elif sec["section_key"] == "summary":
            sec["display_order"] = 2
    client.post(f"/resumes/{original.id}/save", json={"sections": snap["sections"]})

    client.post(
        "/jobs/analyze",
        data={"title": "Junior Dev", "company": "BetaCo", "raw_text": "Looking for Python and Git familiarity."},
    )
    job = JobDescription.query.filter_by(user_id=user.id).first()

    # Re-analyze with expanded JD text
    resp_re = client.post(
        f"/jobs/{job.id}/reanalyze",
        data={"raw_text": "Requirements: Python, Flask, SQL, Docker, AWS. Build scalable APIs and microservices."},
        follow_redirects=True,
    )
    assert resp_re.status_code == 200
    db.session.refresh(job)
    assert "Docker" in job.analysis.required_skills

    # Start tailoring session -> should include project and section_order suggestions alongside summary/skills/experience
    client.post("/tailoring/start", data={"resume_id": original.id, "job_id": job.id}, follow_redirects=True)
    session = TailoringSession.query.filter_by(user_id=user.id).first()
    sec_keys = [s.section_key for s in session.suggestions]
    assert any(k.startswith("projects#") for k in sec_keys)
    assert "section_order" in sec_keys

    # Before approving anything, live preview matches original
    preview_before = build_live_tailored_preview(session)
    assert preview_before == original.snapshot_dict()

    # Require supporting evidence when confirming a missing skill inside Approval Center
    resp_no_ev = client.post(
        f"/tailoring/sessions/{session.id}/confirm-skill",
        data={"skill_name": "SQL", "supporting_evidence": ""},
    )
    assert resp_no_ev.status_code == 400

    resp_with_ev = client.post(
        f"/tailoring/sessions/{session.id}/confirm-skill",
        data={"skill_name": "SQL", "supporting_evidence": "Used SQL in API Gateway project"},
        follow_redirects=True,
    )
    assert resp_with_ev.status_code == 200
    assert Skill.query.filter_by(user_id=user.id, name="SQL").first() is not None

    # Save Docker to learning roadmap without adding to verified profile
    client.post(
        f"/tailoring/sessions/{session.id}/learn-skill",
        data={"skill_name": "Docker", "priority": "high"},
        follow_redirects=True,
    )
    assert LearningProgress.query.filter_by(user_id=user.id, skill_name="Docker").first() is not None
    assert Skill.query.filter_by(user_id=user.id, name="Docker").first() is None

    # Approve all suggestions and apply transactionally
    client.post(f"/tailoring/sessions/{session.id}/bulk", data={"action": "approved"})
    preview_after = build_live_tailored_preview(session)
    assert preview_after != original.snapshot_dict()

    resp_apply = client.post(
        f"/tailoring/sessions/{session.id}/apply",
        data={"new_title": "Tailored Multi Resume"},
        follow_redirects=True,
    )
    assert resp_apply.status_code == 200
    tailored = Resume.query.filter_by(user_id=user.id, is_tailored=True).first()
    assert tailored is not None
    proj_sec = next(s for s in tailored.sections if s.section_key == "projects")
    assert "BetaCo" in proj_sec.content_json["items"][0]["description"] or "Junior Dev" in proj_sec.content_json["items"][0]["description"]


def test_cover_letter_new_version_and_application_full_edit(client, create_user):
    user = create_user(email="clver@example.com", full_name="Vera Version")
    login_client(client, "clver@example.com")

    client.post("/cover-letters/generate", data={"company_name": "Nova", "job_title": "SWE", "tone": "professional"})
    v1 = CoverLetter.query.filter_by(user_id=user.id).first()
    assert v1.version_number == 1

    resp_v2 = client.post(
        f"/cover-letters/{v1.id}",
        data={
            "title": "Nova SWE v2",
            "company_name": "Nova",
            "job_title": "SWE",
            "tone": "confident",
            "content": "Refined v2 cover letter body.",
            "save_mode": "new_version",
        },
        follow_redirects=True,
    )
    assert resp_v2.status_code == 200
    assert CoverLetter.query.filter_by(user_id=user.id).count() == 2
    v2 = CoverLetter.query.filter_by(user_id=user.id, version_number=2).first()
    assert v2 is not None and v2.tone == "confident"

    # Application tracker create + full update
    client.post(
        "/applications/create",
        data={"company": "Nova", "job_title": "SWE", "status": "applied", "applied_date": "2026-12-10"},
    )
    app_rec = JobApplication.query.filter_by(user_id=user.id).first()
    resp_upd = client.post(
        f"/applications/{app_rec.id}/update",
        data={
            "company": "Nova Labs",
            "job_title": "Backend SWE",
            "status": "interview",
            "cover_letter_id": v2.id,
            "notes": "Phone screen scheduled",
        },
        follow_redirects=True,
    )
    assert resp_upd.status_code == 200
    db.session.refresh(app_rec)
    assert app_rec.company == "Nova Labs"
    assert app_rec.status == "interview"
    assert app_rec.cover_letter_id == v2.id
    assert b"Application Activity Over Time" in resp_upd.data


def test_quick_tailor_one_step_flow(client, create_user):
    user = create_user(email="quick@example.com", full_name="Quick Tailor")
    login_client(client, "quick@example.com")
    client.post("/profile/personal", data={"full_name": "Quick Tailor", "email": "quick@example.com", "summary": "Python backend engineer."})
    client.post("/profile/skill", data={"name": "Python"})
    client.post("/resumes/create", data={"title": "Quick Base", "template_key": "overleaf_deedy", "source_mode": "profile"})
    resume = Resume.query.filter_by(user_id=user.id).first()
    assert resume is not None and resume.template_key == "overleaf_deedy"

    resp = client.post(
        "/tailoring/quick-start",
        data={
            "resume_id": resume.id,
            "title": "Backend Engineer",
            "company": "FastCo",
            "raw_text": "We need a Python and Flask engineer with SQL and Docker skills to build REST APIs.",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"AI Tailoring Approval Center" in resp.data
    assert TailoringSession.query.filter_by(user_id=user.id).count() == 1
