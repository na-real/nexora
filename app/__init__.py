"""Flask application factory for NEXORA."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import RequestEntityTooLarge

from app.extensions import csrf, db, limiter, login_manager, migrate
from app.services.ai_service import is_demo_mode
from config import CONFIG_MAP


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the NEXORA Flask application."""
    env_name = (config_name or os.environ.get("FLASK_ENV") or "development").lower()
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_cls)

    if hasattr(config_cls, "validate") and env_name == "production":
        config_cls.validate()

    # Ensure required local private directories exist
    for folder_key in ("INSTANCE_FOLDER", "UPLOAD_FOLDER", "GENERATED_FOLDER"):
        Path(app.config[folder_key]).mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO if not app.debug else logging.DEBUG,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please sign in to access your NEXORA workspace."
    login_manager.login_message_category = "warning"
    csrf.init_app(app)
    limiter.init_app(app)

    # Import models so SQLAlchemy and Flask-Migrate register all metadata
    from app import models  # noqa: F401

    # Register modular Blueprints
    from app.routes.applications import applications_bp
    from app.routes.ats import ats_bp
    from app.routes.auth import auth_bp
    from app.routes.cover_letters import cover_letters_bp
    from app.routes.health import health_bp
    from app.routes.jobs import jobs_bp
    from app.routes.main import main_bp
    from app.routes.profile import profile_bp
    from app.routes.resumes import resumes_bp
    from app.routes.skill_gaps import skill_gaps_bp
    from app.routes.tailoring import tailoring_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(resumes_bp)
    app.register_blueprint(jobs_bp)
    app.register_blueprint(tailoring_bp)
    app.register_blueprint(cover_letters_bp)
    app.register_blueprint(ats_bp)
    app.register_blueprint(skill_gaps_bp)
    app.register_blueprint(applications_bp)

    @app.context_processor
    def inject_globals():
        return {
            "app_name": app.config.get("APP_NAME", "NEXORA"),
            "app_tagline": app.config.get("APP_TAGLINE", "Your Career. Your Next Chapter."),
            "demo_mode": is_demo_mode(),
        }

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self';",
        )
        return response

    @app.errorhandler(CSRFError)
    def handle_csrf_error(_err):
        if request.is_json:
            return jsonify({"error": "Session security token expired. Please refresh the page and try again."}), 400
        return (
            render_template(
                "errors/error.html",
                code=400,
                title="Page Security Token Expired",
                message="Your tab was open for a while or the server restarted. Go back, refresh the page, and submit again.",
                back_url=request.referrer,
            ),
            400,
        )

    @app.errorhandler(404)
    def handle_404(_err):
        return render_template("errors/error.html", code=404, title="Page Not Found", message="The requested resource could not be found or you do not have access to it."), 404

    @app.errorhandler(403)
    def handle_403(_err):
        return render_template("errors/error.html", code=403, title="Access Denied", message="You are not authorized to access this resource."), 403

    @app.errorhandler(RequestEntityTooLarge)
    @app.errorhandler(413)
    def handle_413(_err):
        return render_template("errors/error.html", code=413, title="File Too Large", message=f"Uploaded files must be {app.config['MAX_UPLOAD_MB']} MB or smaller."), 413

    @app.errorhandler(429)
    def handle_429(_err):
        return render_template("errors/error.html", code=429, title="Too Many Requests", message="Rate limit exceeded. Please wait a moment and try again."), 429

    @app.errorhandler(500)
    def handle_500(_err):
        db.session.rollback()
        return render_template("errors/error.html", code=500, title="Unexpected Error", message="Something went wrong while processing your request."), 500

    # Create tables in local dev when DB hasn't been initialized yet (skip during Flask-Migrate CLI)
    if env_name == "development" and "db" not in sys.argv:
        with app.app_context():
            db.create_all()

    return app
