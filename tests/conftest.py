"""Shared pytest fixtures for NEXORA automated test suite."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import pytest

from app import create_app
from app.extensions import db
from app.models.user import User, UserProfile
from app.utils.security import hash_password


@pytest.fixture()
def app():
    """Create an isolated Flask test app with temporary upload/generated directories."""
    temp_root = Path(tempfile.mkdtemp(prefix="nexora_test_"))
    application = create_app("testing")
    application.config.update(
        WTF_CSRF_ENABLED=False,
        UPLOAD_FOLDER=str(temp_root / "uploads"),
        GENERATED_FOLDER=str(temp_root / "generated"),
        INSTANCE_FOLDER=str(temp_root / "instance"),
    )
    Path(application.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(application.config["GENERATED_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(application.config["INSTANCE_FOLDER"]).mkdir(parents=True, exist_ok=True)

    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()

    shutil.rmtree(temp_root, ignore_errors=True)


@pytest.fixture()
def csrf_app():
    """Test app with CSRF explicitly enabled to verify CSRF protection."""
    application = create_app("testing")
    application.config.update(WTF_CSRF_ENABLED=True)
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def create_user(app):
    """Factory fixture to register verified test users."""
    def _make(email: str = "alice@example.com", password: str = "StrongPass123!", full_name: str = "Alice Tester") -> User:
        user = User(
            email=email,
            password_hash=hash_password(password),
            full_name=full_name,
        )
        db.session.add(user)
        db.session.flush()
        db.session.add(UserProfile(user_id=user.id, full_name=full_name, email=email))
        db.session.commit()
        return user

    return _make


def login_client(client, email: str, password: str = "StrongPass123!"):
    return client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=True,
    )
