# Contributing to NEXORA

Thank you for your interest in contributing to **NEXORA**! Please follow these guidelines to keep the codebase clean, secure, and well-tested.

---

## 1. Development Setup

1. Fork the repository and create a feature branch from `main`:
   ```powershell
   git checkout -b feat/your-feature-name
   ```
2. Follow the installation and environment steps in [README.md](README.md) using a Python virtual environment (`.venv`).
3. Keep `OPENAI_API_KEY` blank in `.env` during routine development to run in deterministic Demo Mode, or configure your own local key (never commit `.env`).

---

## 2. Core Engineering Principles

- **Never Fabricate Candidate Data:** AI prompts, services, and UI must never invent employers, metrics, certifications, or add unconfirmed skills directly to a user's resume or profile.
- **Preserve Original Resumes:** Tailoring workflows must always operate through the Approval Center and create new tailored versions transactionally rather than overwriting original resumes.
- **Strict User Ownership:** Every database read, update, export, or delete endpoint must filter by `user_id == current_user.id`.
- **Upload & Secret Hygiene:** Never store uploaded or generated files inside `app/static/`, never commit `.env` or `.db` files, and never log API keys, passwords, or private document text.

---

## 3. Code & Architecture Conventions

- Place HTTP route handlers in `app/routes/` (Flask Blueprints), business logic in `app/services/`, ORM models in `app/models/`, and Pydantic validation contracts in `app/schemas/`.
- Reuse shared helpers in `app/utils/security.py` and `app/services/` instead of duplicating validation or snapshot logic.
- Include concise docstrings on new modules, classes, and public functions.
- If you modify SQLAlchemy models, generate and verify a clean Alembic migration (`flask db migrate` / `flask db upgrade`).

---

## 4. Testing Requirements

All pull requests must pass the full `pytest` suite without requiring paid external API calls:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

When adding a feature or fixing a bug:
1. Add unit/integration tests under `tests/`.
2. Include authorization/isolation tests for any new user-owned endpoints.
3. Verify `git status` contains no `.env`, `.db`, `uploads/*`, or `generated_documents/*` artifacts before committing.
