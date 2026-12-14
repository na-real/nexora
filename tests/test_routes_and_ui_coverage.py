"""Comprehensive route, static asset, template variant, error state, and additional isolation tests."""

from __future__ import annotations

from app.models.career import ATSAnalysis, CoverLetter, JobApplication, SkillGap
from app.models.resume import Resume
from app.services.ats_service import run_ats_analysis
from app.services.cover_letter_service import create_ai_cover_letter
from app.services.document_service import TEMPLATE_STYLES
from app.services.job_service import create_and_analyze_job
from app.services.resume_service import create_resume
from app.services.skill_gap_service import analyze_skill_gaps_for_job
from app.services.tailoring_service import start_tailoring_session
from tests.conftest import login_client


def test_public_routes_and_static_assets(client):
    for path in ("/", "/login", "/register", "/forgot-password"):
        page = client.get(path)
        assert page.status_code == 200
        assert b"data-theme-toggle" in page.data
    assert client.get("/health").status_code == 200

    for asset in (
        "/static/css/nexora.css",
        "/static/js/theme.js",
        "/static/js/nexora.js",
        "/static/images/favicon.svg",
        "/static/images/nexora-logo-dark.svg",
        "/static/images/nexora-logo-light.svg",
    ):
        resp = client.get(asset)
        assert resp.status_code == 200, f"Missing static asset: {asset}"
        assert len(resp.data) > 50
    assert b'[data-theme="dark"]' in client.get("/static/css/nexora.css").data


def test_all_authenticated_navigation_pages_and_empty_states(client, create_user):
    create_user(email="nav@example.com", full_name="Nav Tester")
    login_client(client, "nav@example.com")

    routes = [
        "/dashboard",
        "/profile",
        "/resumes",
        "/resumes/builder",
        "/jobs",
        "/tailoring",
        "/cover-letters",
        "/ats",
        "/skill-gaps",
        "/applications",
        "/settings",
    ]
    for path in routes:
        resp = client.get(path)
        assert resp.status_code == 200, f"Route failed: {path}"
        assert b"NEXORA" in resp.data

    # Unknown route returns custom 404 page
    resp_404 = client.get("/non-existent-nexora-page")
    assert resp_404.status_code == 404
    assert b"Page Not Found" in resp_404.data


def test_all_five_resume_templates_export_cleanly(client, create_user):
    user = create_user(email="tpl@example.com", full_name="Template User")
    login_client(client, "tpl@example.com")
    client.post(
        "/profile/personal",
        data={"full_name": "Template User", "email": "tpl@example.com", "summary": "Experienced software engineer."},
    )
    client.post("/profile/skill", data={"name": "Python"})

    for tpl_key in TEMPLATE_STYLES:
        resume = create_resume(user, f"Resume {tpl_key}", template_key=tpl_key, populate_from_profile=True)
        pdf_resp = client.get(f"/resumes/{resume.id}/export/pdf")
        docx_resp = client.get(f"/resumes/{resume.id}/export/docx")
        assert pdf_resp.status_code == 200 and pdf_resp.data.startswith(b"%PDF-")
        assert docx_resp.status_code == 200 and docx_resp.data.startswith(b"PK\x03\x04")
        assert client.get(f"/resumes/{resume.id}/versions/compare").status_code == 200


def test_extended_cross_user_isolation(client, create_user):
    alice = create_user(email="alice2@example.com", full_name="Alice Two")
    create_user(email="bob2@example.com", full_name="Bob Two")

    alice_resume = create_resume(alice, "Alice Resume")
    alice_job = create_and_analyze_job(
        alice, "Engineer", "Corp", "Remote", "Requires Python, Flask, SQL, and Docker experience."
    )
    alice_session = start_tailoring_session(alice, alice_resume, alice_job)
    alice_cl = create_ai_cover_letter(alice, "Corp", "Engineer", "professional", alice_resume, alice_job)
    alice_ats = run_ats_analysis(alice, alice_resume, alice_job)
    alice_sg = analyze_skill_gaps_for_job(alice, alice_job)

    login_client(client, "bob2@example.com")
    assert client.get(f"/tailoring/sessions/{alice_session.id}").status_code == 404
    assert client.post(f"/tailoring/sessions/{alice_session.id}/apply").status_code == 404
    assert client.get(f"/cover-letters/{alice_cl.id}").status_code == 404
    assert client.get(f"/cover-letters/{alice_cl.id}/export/pdf").status_code == 404
    assert client.get(f"/ats/reports/{alice_ats.id}").status_code == 404
    assert client.get(f"/skill-gaps/reports/{alice_sg.id}").status_code == 404

    assert isinstance(alice_ats, ATSAnalysis)
    assert isinstance(alice_cl, CoverLetter)
    assert isinstance(alice_sg, SkillGap)
    assert isinstance(alice_resume, Resume)
    assert JobApplication.query.filter_by(user_id=alice.id).count() == 0
