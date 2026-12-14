"""Health check blueprint for deployment monitoring."""

from flask import Blueprint, jsonify
from sqlalchemy import text

from app.extensions import db

health_bp = Blueprint("health", __name__)


@health_bp.route("/health", methods=["GET"])
def health_check():
    """Return service and database readiness status."""
    try:
        db.session.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:
        return jsonify({"status": "degraded", "database": "error"}), 503

    return jsonify({"status": "ok", "service": "NEXORA", "database": db_status}), 200
