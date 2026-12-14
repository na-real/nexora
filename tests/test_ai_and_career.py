"""Job analysis, AI schema validation (mocked), tailoring approval workflow, cover letters, ATS, skill gaps, and tracker tests."""

from __future__ import annotations

import io
import json
from types import SimpleNamespace

from app.extensions import db
from app.models.career import ATSAnalysis, CoverLetter, JobApplication, LearningProgress, SkillGap
from app.models.job import JobDescription
from app.models.resume import Resume
from app.models.tailoring import SuggestionApproval, TailoringSession
from app.models.user import Skill
from app.services import ai_service
from tests.conftest import login_client


def test_job_analysis_and_editing(client, create_user):
    user = create_user(email="jobs@example.com")
    login_client(client, "jobs@example.com")

    jd_text = (
        "Senior Python Backend Engineer\n"
        "Requirements:\n"
        "- Build REST APIs using Python, Flask, SQL, and PostgreSQL.\n"
        "Preferred:\n"
        "- Experience with Docker, Kubernetes, and AWS.\n"
    )
    resp = client.post(
        "/jobs/analyze",
        data={"title": "Python Backend Engineer", "company": "Acme Tech", "location": "Remote", "raw_text": jd_text},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    jd = JobDescription.query.filter_by(user_id=user.id).first()
    assert jd is not None
    assert jd.analysis is not None
    assert "Python" in jd.analysis.required_skills
    assert "Docker" in jd.analysis.preferred_skills

    # Upload TXT JD
    resp_txt = client.post(
        "/jobs/analyze",
        data={"job_file": (io.BytesIO(jd_text.encode("utf-8")), "jd.txt"), "title": "Uploaded TXT Role"},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert resp_txt.status_code == 200
    assert JobDescription.query.filter_by(user_id=user.id).count() == 2

    # User edits job analysis
    resp_edit = client.post(
        f"/jobs/{jd.id}/analysis",
        data={
            "extracted_title": "Lead Python Engineer",
            "extracted_company": "Acme Tech",
            "required_skills": "Python, Flask, PostgreSQL",
            "preferred_skills": "Docker, Kubernetes",
            "technical_skills": "Python, Flask, SQL",
            "soft_skills": "Communication",
            "tools_technologies": "Docker",
            "certifications": "",
            "important_keywords": "Python, Flask, REST API",
            "responsibilities": "Design APIs\nWrite tests",
            "required_experience": "2+ years",
            "education_requirements": "B.S. Computer Science",
        },
        follow_redirects=True,
    )
    assert resp_edit.status_code == 200
    db.session.refresh(jd.analysis)
    assert jd.analysis.user_edited is True
    assert jd.analysis.extracted_title == "Lead Python Engineer"


def test_tailoring_approval_rejection_edit_and_original_preservation(client, create_user):
    user = create_user(email="tailor@example.com", full_name="Chris Tailor")
    login_client(client, "tailor@example.com")

    client.post(
        "/profile/personal",
        data={"full_name": "Chris Tailor", "email": "tailor@example.com", "summary": "Backend developer using Python."},
    )
    client.post("/profile/skill", data={"name": "Python"})
    client.post("/profile/skill", data={"name": "Linux"})
    client.post("/profile/skill", data={"name": "Git"})
    client.post(
        "/profile/experience",
        data={
            "company": "StartUp",
            "position": "Junior Dev",
            "responsibilities": "Maintained Flask backend services.",
            "technologies": "Python, Flask",
        },
    )
    client.post("/resumes/create", data={"title": "Original Resume", "source_mode": "profile"})
    original = Resume.query.filter_by(user_id=user.id).first()
    original_snapshot_before = original.snapshot_dict()

    client.post(
        "/jobs/analyze",
        data={
            "title": "Platform Python Engineer",
            "company": "NexCorp",
            "raw_text": "Required: Python, Linux, Docker, Kubernetes, CI/CD, AWS. Build reliable services.",
        },
    )
    job = JobDescription.query.filter_by(user_id=user.id).first()

    # Start tailoring session
    resp_start = client.post("/tailoring/start", data={"resume_id": original.id, "job_id": job.id}, follow_redirects=True)
    assert resp_start.status_code == 200
    session = TailoringSession.query.filter_by(user_id=user.id).first()
    assert session is not None
    assert len(session.suggestions) >= 2

    # Missing skills should be classified separately and NEVER auto-added to user's profile skills
    missing = session.missing_skills_json
    assert "Docker" in missing["missing_mandatory_skills"]
    assert Skill.query.filter_by(user_id=user.id, name="Docker").first() is None

    # Approve suggestion 0, Edit suggestion 1, Reject suggestion 2 (if present)
    sugs = session.suggestions
    client.post(
        f"/tailoring/sessions/{session.id}/suggestions/{sugs[0].id}/decide",
        data={"action": "approved"},
    )
    client.post(
        f"/tailoring/sessions/{session.id}/suggestions/{sugs[1].id}/decide",
        data={"action": "edited", "edited_text": "Python, Linux, Git"},
    )
    if len(sugs) > 2:
        client.post(
            f"/tailoring/sessions/{session.id}/suggestions/{sugs[2].id}/decide",
            data={"action": "rejected"},
        )

    assert SuggestionApproval.query.filter_by(user_id=user.id).count() >= 2

    # Apply approved changes transactionally -> creates NEW resume, original stays untouched!
    resp_apply = client.post(
        f"/tailoring/sessions/{session.id}/apply",
        data={"new_title": "Tailored Platform Resume"},
        follow_redirects=True,
    )
    assert resp_apply.status_code == 200
    db.session.refresh(original)
    assert original.snapshot_dict() == original_snapshot_before

    tailored = Resume.query.filter_by(user_id=user.id, is_tailored=True).first()
    assert tailored is not None
    assert tailored.title == "Tailored Platform Resume"
    assert tailored.parent_resume_id == original.id
    assert tailored.target_job_id == job.id


def test_mocked_openai_sdk_validation_and_fallback(app, monkeypatch):
    """Verify live OpenAI parsing path with mocked SDK responses and graceful invalid-JSON fallback."""
    class FakeClient:
        def __init__(self, payload_str: str):
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **_kwargs: SimpleNamespace(
                        choices=[SimpleNamespace(message=SimpleNamespace(content=payload_str))]
                    )
                )
            )

    app.config["OPENAI_API_KEY"] = "mock-openai-api-key"
    valid_json = json.dumps({
        "extracted_title": "ML Engineer",
        "extracted_company": "DeepTech",
        "required_skills": ["Python", "PyTorch"],
        "preferred_skills": ["Docker"],
        "technical_skills": ["Python", "PyTorch"],
        "soft_skills": ["Communication"],
        "responsibilities": ["Train models"],
        "required_experience": "2 years",
        "education_requirements": "B.S.",
        "tools_technologies": ["PyTorch"],
        "certifications": [],
        "important_keywords": ["Python", "PyTorch"],
    })
    monkeypatch.setattr(ai_service, "_get_client", lambda: FakeClient(valid_json))
    res, demo = ai_service.extract_job_description("ML Engineer at DeepTech requiring Python and PyTorch.")
    assert demo is False
    assert res.extracted_title == "ML Engineer"
    assert "PyTorch" in res.required_skills

    # Invalid JSON from OpenAI must fall back cleanly to Demo Mode without crashing
    monkeypatch.setattr(ai_service, "_get_client", lambda: FakeClient("{broken json"))
    res_fb, demo_fb = ai_service.extract_job_description("Backend engineer requiring Python and SQL.")
    assert demo_fb is True
    assert "Python" in res_fb.technical_skills


def test_cover_letter_ats_skill_gap_and_application_tracker(client, create_user):
    user = create_user(email="career@example.com", full_name="Taylor Career")
    login_client(client, "career@example.com")

    client.post(
        "/profile/personal",
        data={"full_name": "Taylor Career", "email": "career@example.com", "phone": "555-0199", "summary": "Full-stack Python engineer."},
    )
    client.post("/profile/skill", data={"name": "Python"})
    client.post("/profile/skill", data={"name": "Flask"})
    client.post("/resumes/create", data={"title": "Career Resume", "source_mode": "profile"})
    resume = Resume.query.filter_by(user_id=user.id).first()

    client.post(
        "/jobs/analyze",
        data={
            "title": "Software Engineer",
            "company": "Orbit Labs",
            "raw_text": "Requirements: Python, Flask, Docker, AWS. Build scalable APIs.",
        },
    )
    job = JobDescription.query.filter_by(user_id=user.id).first()

    # 1. Cover Letter Studio + PDF/DOCX export
    resp_cl = client.post(
        "/cover-letters/generate",
        data={"resume_id": resume.id, "job_id": job.id, "company_name": "Orbit Labs", "job_title": "Software Engineer", "tone": "confident"},
        follow_redirects=True,
    )
    assert resp_cl.status_code == 200
    cl = CoverLetter.query.filter_by(user_id=user.id).first()
    assert cl is not None
    assert "Orbit Labs" in cl.content
    assert client.get(f"/cover-letters/{cl.id}/export/pdf").data.startswith(b"%PDF-")
    assert client.get(f"/cover-letters/{cl.id}/export/docx").data.startswith(b"PK\x03\x04")

    # 2. ATS Analyzer
    resp_ats = client.post("/ats/analyze", data={"resume_id": resume.id, "job_id": job.id}, follow_redirects=True)
    assert resp_ats.status_code == 200
    ats = ATSAnalysis.query.filter_by(user_id=user.id).first()
    assert ats is not None
    assert 0 <= ats.overall_score <= 100
    assert "estimate" in ats.score_explanation.lower()

    # 3. Skill Gap Analysis & explicit user skill confirmation
    resp_sg = client.post("/skill-gaps/analyze", data={"job_id": job.id}, follow_redirects=True)
    assert resp_sg.status_code == 200
    sg = SkillGap.query.filter_by(user_id=user.id).first()
    assert sg is not None
    assert "Docker" in sg.missing_mandatory_skills
    lp = LearningProgress.query.filter_by(user_id=user.id, skill_name="Docker").first()
    assert lp is not None

    # Update learning status without promoting to verified profile
    client.post(f"/skill-gaps/learning/{lp.id}/status", data={"status": "learning"}, follow_redirects=True)
    assert Skill.query.filter_by(user_id=user.id, name="Docker").first() is None

    # Explicitly confirm Docker into verified profile
    client.post(
        "/skill-gaps/confirm-skill",
        data={"skill_name": "Docker", "proficiency": "intermediate", "supporting_evidence": "Built Dockerized Flask app"},
        follow_redirects=True,
    )
    assert Skill.query.filter_by(user_id=user.id, name="Docker").first() is not None

    # 4. Job Application Tracker
    resp_app = client.post(
        "/applications/create",
        data={
            "company": "Orbit Labs",
            "job_title": "Software Engineer",
            "status": "applied",
            "applied_date": "2026-12-10",
            "resume_id": resume.id,
            "cover_letter_id": cl.id,
            "job_description_id": job.id,
            "notes": "Submitted via careers portal.",
        },
        follow_redirects=True,
    )
    assert resp_app.status_code == 200
    app_rec = JobApplication.query.filter_by(user_id=user.id).first()
    assert app_rec is not None
    assert app_rec.status == "applied"
    assert b"Orbit Labs" in client.get("/dashboard").data
