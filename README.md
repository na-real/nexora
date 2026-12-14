# NEXORA — AI-Powered Resume, Cover Letter & Career Intelligence Platform

**Tagline:** *Your Career. Your Next Chapter.*

- **Live Deployment (Fly.io):** https://nexora-shimmering-voice-4094.fly.dev/
- **Repository:** https://github.com/na-real/nexora
- **Architecture Docs:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

NEXORA is a full-stack, security-first career intelligence platform built with Python, Flask, SQLAlchemy, and the OpenAI Python SDK. It helps students, fresh graduates, job seekers, and experienced professionals build accurate, ATS-readable resumes from a verified career profile, analyze job descriptions, inspect and approve every AI tailoring suggestion side-by-side, generate personalized cover letters, evaluate estimated ATS compatibility, map skill gaps into a learning roadmap, and track job applications end-to-end.

---

## 1. Product Vision

Most resume generators overwrite user data or invent qualifications. NEXORA is built around four strict principles:
- **Verified Profile as Source of Truth:** Personal info, education, work experience, projects, confirmed skills, and certifications live in a normalized profile.
- **Zero Fabrication:** Missing skills are never silently added to a resume, and unstated metrics are never invented.
- **Human-in-the-Loop Approval:** Every AI tailoring suggestion is displayed side-by-side with its reason, linked requirement, and supporting evidence. Users approve, reject, or edit each change before a new tailored resume version is created transactionally—preserving the original resume untouched.
- **Graceful Demo Mode:** When `OPENAI_API_KEY` is absent, NEXORA runs transparently in deterministic Demo Mode so the entire workflow can be evaluated locally and tested without paid API calls.

---

## 2. Feature List

1. **Authentication & Security:** Registration, login, logout, Argon2id password hashing, time-limited SHA-256 password reset workflow, CSRF protection, rate limiting, strict `user_id` ownership isolation, security headers, and upload validation.
2. **Verified Career Profile:** Manage Personal Info, Education, Work Experience, Projects, Confirmed Skills (with categories & proficiency), Certifications, and Awards/Publications/Volunteering.
3. **Resume Builder & Version Control:** Create from profile or blank scratch, import PDF/DOCX resumes, edit sections, reorder sections, switch across **5 distinct ATS-readable templates** (`Classic Professional`, `Modern Minimal`, `Software Engineer / Technical`, `Student / Fresher`, `Executive Professional`), adjust font size and spacing, live preview, auto-save, duplicate/rename, compare versions, restore historical snapshots, and export matching **PDF** (ReportLab) and **DOCX** (python-docx).
4. **Job Description Analyzer:** Paste job text or upload PDF, DOCX, or TXT postings; extract and separate mandatory vs. preferred skills, technical/soft skills, tools, responsibilities, experience, education, and keywords; edit and refine extracted requirements.
5. **AI Resume Tailoring & Approval Center:** Compare resume + verified profile against analyzed job requirements, inspect missing skills separately, review section-by-section side-by-side diffs, approve/reject/edit individual or bulk suggestions, and transactionally generate a new tailored resume version.
6. **Cover Letter Studio:** Generate personalized cover letters in 5 tones (`Professional`, `Confident`, `Enthusiastic`, `Concise`, `Formal`), edit manually, version, and export to PDF and DOCX.
7. **ATS Resume Compatibility Analyzer:** Deterministic scoring across section structure, contact completeness, readability, and keyword/skills coverage with transparent score calculation and supplementary AI feedback (clearly labeled as an estimate).
8. **Skill Gap Analyzer & Learning Roadmap:** Classify matched, additional, missing mandatory, and missing preferred skills; track learning progress (`Not started`, `Learning`, `Practicing`, `Completed`); promote skills to verified profile only after explicit user confirmation.
9. **Job Application Tracker:** Track companies, roles, statuses (`Interested` through `Offer`/`Rejected`/`Withdrawn`), dates, notes, and linked tailored resumes/cover letters with real database-backed analytics.
10. **Deployment & Health Readiness:** `/health` readiness endpoint, separate `DevelopmentConfig` / `TestingConfig` / `ProductionConfig`, PostgreSQL (`psycopg`) + SQLite support, Flask-Migrate migrations, and Waitress / Gunicorn WSGI entry points.

---

## 3. Live App & Key Screens

Try NEXORA live at **https://nexora-shimmering-voice-4094.fly.dev/** or start it locally (`python run.py` -> `http://127.0.0.1:5000`) to explore every workflow:

- **Landing & Auth** (`/`, `/login`, `/register`) — NEXORA navy & electric-blue SaaS identity with Argon2id auth.
- **Career Dashboard** (`/dashboard`) — Profile completion meter, recent resumes/cover letters, ATS summary, and application stats.
- **Visual Resume Builder** (`/resumes/builder`) — Structured section & entry editor with live 5-template preview and PDF/DOCX export.
- **Job Description Analyzer** (`/jobs`) — Mandatory vs. preferred requirement extraction, editable tags, and raw JD re-analysis.
- **AI Tailoring Approval Center** (`/tailoring`) — Side-by-side diffs, live approved preview, missing skill classification, and audit history.
- **Cover Letter Studio, ATS Analyzer, Skill Gap Roadmap & Tracker** (`/cover-letters`, `/ats`, `/skill-gaps`, `/applications`).

---

## 4. Technology Stack

| Layer | Technology |
|---|---|
| **Backend** | Python 3.13, Flask 3.1, Flask-Login, Flask-WTF (CSRF), Flask-Limiter, Flask-Migrate |
| **ORM & Database** | SQLAlchemy 2.0, SQLite (local dev/tests), PostgreSQL via `psycopg` (production) |
| **AI & Validation** | Official OpenAI Python SDK (`openai`), Pydantic v2 structured JSON validation |
| **Documents** | PyMuPDF (`fitz`) PDF extraction, ReportLab PDF generation, `python-docx` DOCX read/write |
| **Security** | `argon2-cffi` (Argon2id), magic-byte upload validation, CSP & security headers |
| **Frontend** | Semantic HTML5, custom SaaS CSS3 design system, modular ES6+ Fetch API |
| **Testing & WSGI** | `pytest`, Flask test client, `waitress` (Windows/cross-platform), `gunicorn` (Linux) |

---

## 5. Architecture Overview

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the complete system architecture, data model table, AI truthfulness pipeline, and security boundaries.

- **Application Factory (`app/__init__.py`):** Configures environment settings, extensions, security headers, error handlers, and modular Blueprints.
- **Models (`app/models/`):** Normalized tables with foreign keys, indexes, UTC timestamps, and snapshot history (`User`, `UserProfile`, `Education`, `Experience`, `Project`, `Skill`, `Certification`, `AdditionalItem`, `Resume`, `ResumeSection`, `ResumeVersion`, `JobDescription`, `JobAnalysis`, `TailoringSession`, `TailoringSuggestion`, `SuggestionApproval`, `CoverLetter`, `ATSAnalysis`, `SkillGap`, `LearningProgress`, `JobApplication`).
- **Services (`app/services/`):** Reusable business logic cleanly separated from HTTP routes (`ai_service.py`, `document_service.py`, `profile_service.py`, `resume_service.py`, `job_service.py`, `tailoring_service.py`, `ats_service.py`, `skill_gap_service.py`, `cover_letter_service.py`).
- **Schemas (`app/schemas/ai_schemas.py`):** Pydantic models enforcing strict JSON contracts on all AI outputs.

---

## 6. Folder Structure

```text
NEXORA/
├── app/
│   ├── __init__.py
│   ├── extensions.py
│   ├── models/
│   ├── routes/
│   ├── schemas/
│   ├── services/
│   ├── static/
│   │   ├── css/
│   │   ├── js/
│   │   └── images/
│   ├── templates/
│   └── utils/
├── docs/
│   └── ARCHITECTURE.md
├── migrations/
├── tests/
├── uploads/               # Private uploaded resumes/JDs (gitignored)
├── generated_documents/   # Private generated PDFs/DOCXs (gitignored)
├── instance/              # Local SQLite database (gitignored)
├── config.py
├── requirements.txt
├── .env.example
├── .gitignore
├── Procfile
├── run.py
└── README.md
```

---

## 7. Windows 11 Installation & Python Environment Setup

Open **Windows PowerShell**, clone the repository, and set up the virtual environment:

```powershell
# 1. Clone the repository
git clone https://github.com/na-real/nexora.git
cd nexora

# 2. Verify Python 3.11+ is installed
python --version

# 3. Create a virtual environment
python -m venv .venv

# 4. Activate the virtual environment
.\.venv\Scripts\Activate.ps1

# 5. Upgrade pip and install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt
```

*(If PowerShell blocks script execution, run `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` once.)*

---

## 8. Environment Variables & OpenAI API Configuration

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

Edit `.env`:
- `SECRET_KEY`: Set a strong random key (generate one with `python -c "import secrets; print(secrets.token_hex(32))"`).
- `FLASK_ENV`: `development` locally, `production` when deployed.
- `DATABASE_URL`: Leave blank for local SQLite (`instance/nexora_dev.db`), or set your PostgreSQL URI:
  `postgresql+psycopg://nexora_user:your_password@localhost:5432/nexora`
- `OPENAI_API_KEY`: Optional. Add your OpenAI API key for live AI responses; leave blank to run in **Demo Mode**.
- `OPENAI_MODEL`: Configurable model name (default: `gpt-4o-mini`).

---

## 9. Database Configuration & Migrations

The Alembic migration repository (`migrations/`) is already initialized. Apply the schema migrations with Flask-Migrate:

```powershell
$env:FLASK_APP = "run.py"
flask db upgrade
```

*(When adding future model changes, run `flask db migrate -m "Describe change"` followed by `flask db upgrade`. In `development` mode, `create_app()` also ensures tables exist automatically via `db.create_all()` if migrations haven't been run yet.)*

---

## 10. Running the Application (Windows PowerShell)

### Development Server
```powershell
.\.venv\Scripts\Activate.ps1
python run.py
```
Visit: `http://127.0.0.1:5000`

### Production WSGI Server on Windows (Waitress)
```powershell
$env:FLASK_ENV = "production"
$env:SECRET_KEY = "your-strong-production-secret"
.\.venv\Scripts\waitress-serve.exe --host=0.0.0.0 --port=8000 run:app
```

---

## 11. Running Automated Tests

Run the full `pytest` suite (19 unit, integration, document, route, and security tests using isolated in-memory SQLite and mocked/deterministic AI—no paid API calls required):

```powershell
.\.venv\Scripts\Activate.ps1
pytest -v
```

---

## 12. Deployment Instructions

### Fly.io (Live Production Setup)
1. Install `flyctl` and sign in (`fly auth login`).
2. Configure `SECRET_KEY` and `FLASK_ENV=production` as Fly secrets:
   ```powershell
   fly secrets set SECRET_KEY="<strong-random-hex>" FLASK_ENV=production
   ```
3. Launch / deploy using the production `Dockerfile` (runs `flask db upgrade` then `gunicorn` on port `8080`):
   ```powershell
   fly deploy --remote-only
   ```
4. Verify with `fly status` and `GET /health` (`{"database":"ok","service":"NEXORA","status":"ok"}`).

### Generic Cloud / Linux Hosting
1. Provision a PostgreSQL database and set `DATABASE_URL`.
2. Set `FLASK_ENV=production`, a strong `SECRET_KEY`, `SESSION_COOKIE_SECURE=true`, and optionally `OPENAI_API_KEY`.
3. Run database migrations: `flask db upgrade`.
4. Start with `gunicorn -w 4 -b 0.0.0.0:$PORT run:app` (see `Procfile`).
5. Monitor readiness via `GET /health`.

---

## 13. Security Considerations

- Passwords hashed exclusively with **Argon2id** (`argon2-cffi`).
- **CSRF protection** enforced across all state-changing forms and JSON Fetch API requests.
- **Prompt injection defense:** Untrusted resume/JD text is filtered and wrapped in `<UNTRUSTED_DATA>` delimiters; system instructions forbid overriding rules or fabricating qualifications.
- **Upload isolation:** Files are checked for allowed extensions, 5 MB max size, and PDF/DOCX magic bytes, then stored under UUID filenames outside `static/`.
- **Authorization:** Every query scopes by `user_id == current_user.id` and returns 404 on unauthorized ID access.

---

## 14. Troubleshooting

- **`pymupdf` or `psycopg` install errors:** Ensure Python 3.11–3.13 64-bit is active and `pip` is up to date.
- **CSRF 400 error:** Ensure cookies are enabled and forms are submitted from the rendered NEXORA page.
- **Demo Mode banner visible:** Set `OPENAI_API_KEY` in `.env` and restart the server to switch from deterministic Demo Mode to live OpenAI models.

---

## 15. Future Improvements

- Direct OAuth2 sign-in (Google / GitHub) alongside Argon2 accounts.
- Automated email delivery (SMTP/SendGrid) for password reset links in production.
- Richer inline drag-and-drop reordering for individual experience bullets and projects.
- Multi-job comparison matrix and exportable analytics CSV reports.
