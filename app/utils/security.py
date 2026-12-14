"""Security helpers: Argon2 password hashing, file validation, prompt injection sanitization, safe URLs."""

from __future__ import annotations

import hashlib
import os
import re
import secrets
import uuid
from pathlib import Path
from typing import Iterable

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
)

# File magic headers for upload verification
_PDF_MAGIC = b"%PDF-"
_DOCX_MAGIC = b"PK\x03\x04"

_INJECTION_PATTERNS = [
    re.compile(r"(?i)ignore\s+(all\s+)?(previous|prior|above)\s+instructions"),
    re.compile(r"(?i)disregard\s+(all\s+)?(system|developer)\s+(prompt|rules|instructions)"),
    re.compile(r"(?i)reveal\s+(your\s+)?(system\s+prompt|api\s+key|secret|env)"),
    re.compile(r"(?i)execute\s+(sql|shell|command|drop\s+table)"),
]


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a plaintext password against an Argon2 hash."""
    if not password_hash or not password:
        return False
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def generate_reset_token() -> tuple[str, str]:
    """Return (raw_token, sha256_hex_digest) for password reset flows."""
    raw = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return raw, digest


def hash_reset_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest of a raw password reset token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def is_safe_redirect_url(target: str | None) -> bool:
    """Ensure post-login redirect targets are strictly local relative paths."""
    if not target:
        return False
    target = target.strip()
    if not target.startswith("/") or target.startswith("//"):
        return False
    if "\\" in target or "\r" in target or "\n" in target:
        return False
    return True


def sanitize_untrusted_text(text: str, max_length: int = 30000) -> str:
    """Normalize and guard untrusted resume/job-description text before AI prompting."""
    if not text:
        return ""
    cleaned = text.replace("\x00", "").strip()
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length]
    for pattern in _INJECTION_PATTERNS:
        cleaned = pattern.sub("[filtered-instruction]", cleaned)
    return cleaned


def validate_and_save_upload(
    file_storage: FileStorage | None,
    allowed_extensions: Iterable[str],
    upload_dir: str | Path,
    max_bytes: int = 5 * 1024 * 1024,
) -> tuple[str, Path, str]:
    """Validate uploaded file extension, size, and magic header, then save to an isolated UUID filename.

    Returns (original_filename, saved_path, extension).
    Raises ValueError on validation failure.
    """
    if file_storage is None or not file_storage.filename:
        raise ValueError("No file was provided.")

    original_name = secure_filename(file_storage.filename)
    if not original_name or "." not in original_name:
        raise ValueError("Invalid filename or missing file extension.")

    ext = original_name.rsplit(".", 1)[1].lower()
    allowed = {e.lower().lstrip(".") for e in allowed_extensions}
    if ext not in allowed:
        raise ValueError(f"Unsupported file format '.{ext}'. Allowed: {', '.join(sorted(allowed))}.")

    stream = file_storage.stream
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(0)
    if size <= 0:
        raise ValueError("Uploaded file is empty.")
    if size > max_bytes:
        raise ValueError(f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.")

    header = stream.read(16)
    stream.seek(0)

    if ext == "pdf" and not header.startswith(_PDF_MAGIC):
        raise ValueError("File content does not match PDF signature.")
    if ext == "docx" and not header.startswith(_DOCX_MAGIC):
        raise ValueError("File content does not match DOCX (ZIP) signature.")
    if ext == "txt":
        sample = stream.read(4096)
        stream.seek(0)
        if b"\x00" in sample:
            raise ValueError("Text file appears to contain binary content.")

    dest_dir = Path(upload_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex}.{ext}"
    dest_path = dest_dir / unique_name
    file_storage.save(str(dest_path))

    return original_name, dest_path, ext


def mask_email(email: str) -> str:
    """Mask email for safe logging."""
    if "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    prefix = local[:2] if len(local) > 2 else local[:1]
    return f"{prefix}***@{domain}"
