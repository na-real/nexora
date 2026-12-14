"""Landing page and authenticated user dashboard blueprint."""

from flask import Blueprint, redirect, render_template, url_for
from flask_login import current_user, login_required

from app.models.career import ATSAnalysis, CoverLetter, JobApplication, LearningProgress, SkillGap
from app.models.job import JobDescription
from app.models.resume import Resume

main_bp = Blueprint("main", __name__)


@main_bp.route("/", methods=["GET"])
def index():
    """Public product landing page or redirect directly to dashboard when authenticated."""
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return render_template("landing.html")


@main_bp.route("/dashboard", methods=["GET"])
@login_required
def dashboard():
    """Main career intelligence dashboard populated strictly from database records."""
    resumes = Resume.query.filter_by(user_id=current_user.id).order_by(Resume.updated_at.desc()).all()
    cover_letters = (
        CoverLetter.query.filter_by(user_id=current_user.id)
        .order_by(CoverLetter.updated_at.desc())
        .limit(5)
        .all()
    )
    applications = (
        JobApplication.query.filter_by(user_id=current_user.id)
        .order_by(JobApplication.updated_at.desc())
        .all()
    )
    latest_ats = (
        ATSAnalysis.query.filter_by(user_id=current_user.id)
        .order_by(ATSAnalysis.created_at.desc())
        .first()
    )
    latest_skill_gap = (
        SkillGap.query.filter_by(user_id=current_user.id)
        .order_by(SkillGap.created_at.desc())
        .first()
    )
    learning_items = LearningProgress.query.filter_by(user_id=current_user.id).all()
    jobs_count = JobDescription.query.filter_by(user_id=current_user.id).count()

    app_stats = {
        "total": len(applications),
        "applied": sum(1 for a in applications if a.status in ("applied", "assessment", "interview", "offer")),
        "interviews": sum(1 for a in applications if a.status == "interview"),
        "offers": sum(1 for a in applications if a.status == "offer"),
    }

    return render_template(
        "dashboard.html",
        profile_completion=current_user.profile_completion_percentage(),
        total_resumes=len(resumes),
        recent_resumes=resumes[:5],
        recent_cover_letters=cover_letters,
        recent_applications=applications[:5],
        latest_ats=latest_ats,
        latest_skill_gap=latest_skill_gap,
        learning_count=len(learning_items),
        jobs_count=jobs_count,
        app_stats=app_stats,
    )
