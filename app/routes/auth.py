"""Authentication, session management, password reset, and account settings blueprint."""

from __future__ import annotations

import logging
from datetime import timedelta

from email_validator import EmailNotValidError, validate_email
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db, limiter
from app.models import utcnow
from app.models.user import PasswordResetToken, User, UserProfile
from app.utils.security import (
    generate_reset_token,
    hash_password,
    hash_reset_token,
    is_safe_redirect_url,
    mask_email,
    verify_password,
)

logger = logging.getLogger(__name__)
auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
@limiter.limit("15 per minute")
def register():
    """User registration with Argon2 password hashing and input validation."""
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        raw_email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if len(full_name) < 2 or len(full_name) > 150:
            flash("Please enter your full name (2–150 characters).", "error")
            return render_template("auth/register.html", full_name=full_name, email=raw_email), 400

        try:
            valid = validate_email(raw_email, check_deliverability=False)
            email = valid.normalized.lower()
        except EmailNotValidError:
            flash("Please provide a valid email address.", "error")
            return render_template("auth/register.html", full_name=full_name, email=raw_email), 400

        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "error")
            return render_template("auth/register.html", full_name=full_name, email=email), 400

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("auth/register.html", full_name=full_name, email=email), 400

        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "error")
            return render_template("auth/register.html", full_name=full_name, email=email), 409

        user = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            last_login_at=utcnow(),
        )
        db.session.add(user)
        db.session.flush()

        profile = UserProfile(
            user_id=user.id,
            full_name=full_name,
            email=email,
        )
        db.session.add(profile)
        db.session.commit()

        logger.info("Registered new user %s", mask_email(email))
        login_user(user)
        flash("Welcome to NEXORA! Complete your career profile to get started.", "success")
        return redirect(url_for("main.dashboard"))

    return render_template("auth/register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("20 per minute")
def login():
    """User login with rate limiting and safe redirect validation."""
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = bool(request.form.get("remember"))

        user = User.query.filter_by(email=email).first()
        if not user or not verify_password(user.password_hash, password):
            flash("Invalid email or password.", "error")
            return render_template("auth/login.html", email=email), 401

        if not user.is_active:
            flash("This account is inactive.", "error")
            return render_template("auth/login.html", email=email), 403

        user.last_login_at = utcnow()
        db.session.commit()
        login_user(user, remember=remember)

        next_url = request.args.get("next") or request.form.get("next")
        if is_safe_redirect_url(next_url):
            return redirect(next_url)
        return redirect(url_for("main.dashboard"))

    return render_template("auth/login.html")


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """Log out current user securely via POST + CSRF."""
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def forgot_password():
    """Initiate a time-limited password reset token."""
    demo_reset_link = None
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        user = User.query.filter_by(email=email).first()
        if user:
            raw_token, digest = generate_reset_token()
            expiry_sec = int(current_app.config.get("PASSWORD_RESET_EXPIRY_SECONDS", 3600))
            prt = PasswordResetToken(
                user_id=user.id,
                token_hash=digest,
                expires_at=utcnow() + timedelta(seconds=expiry_sec),
            )
            db.session.add(prt)
            db.session.commit()
            if current_app.config.get("DEBUG") or current_app.config.get("TESTING"):
                demo_reset_link = url_for("auth.reset_password", token=raw_token, _external=False)
            logger.info("Issued password reset token for %s", mask_email(email))

        flash(
            "If an account exists for that email, password reset instructions have been generated.",
            "success",
        )
        return render_template("auth/forgot_password.html", demo_reset_link=demo_reset_link)

    return render_template("auth/forgot_password.html", demo_reset_link=demo_reset_link)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
@limiter.limit("15 per minute")
def reset_password(token: str):
    """Verify reset token and update password."""
    digest = hash_reset_token(token)
    prt = PasswordResetToken.query.filter_by(token_hash=digest).first()
    if not prt or not prt.is_valid():
        flash("This password reset link is invalid or has expired.", "error")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "error")
            return render_template("auth/reset_password.html", token=token), 400
        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("auth/reset_password.html", token=token), 400

        prt.user.password_hash = hash_password(password)
        prt.used_at = utcnow()
        db.session.commit()
        flash("Your password has been updated. Please sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", token=token)


@auth_bp.route("/settings", methods=["GET", "POST"])
@login_required
def account_settings():
    """Account settings: update account name, password, and view environment AI status."""
    if request.method == "POST":
        action = request.form.get("action")
        if action == "update_account":
            full_name = (request.form.get("full_name") or "").strip()
            if len(full_name) < 2 or len(full_name) > 150:
                flash("Full name must be between 2 and 150 characters.", "error")
                return redirect(url_for("auth.account_settings"))
            current_user.full_name = full_name
            if current_user.profile:
                current_user.profile.full_name = full_name
            db.session.commit()
            flash("Account details updated.", "success")
            return redirect(url_for("auth.account_settings"))

        if action == "change_password":
            current_pw = request.form.get("current_password") or ""
            new_pw = request.form.get("new_password") or ""
            confirm_pw = request.form.get("confirm_password") or ""
            if not verify_password(current_user.password_hash, current_pw):
                flash("Current password is incorrect.", "error")
                return redirect(url_for("auth.account_settings"))
            if len(new_pw) < 8 or new_pw != confirm_pw:
                flash("New password must be at least 8 characters and match confirmation.", "error")
                return redirect(url_for("auth.account_settings"))
            current_user.password_hash = hash_password(new_pw)
            db.session.commit()
            flash("Password updated successfully.", "success")
            return redirect(url_for("auth.account_settings"))

    return render_template(
        "settings.html",
        ai_model=current_app.config.get("OPENAI_MODEL", "gpt-4o-mini"),
    )
