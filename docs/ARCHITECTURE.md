# NEXORA — System Architecture

This document describes the software architecture, data model, AI pipeline, security boundaries, and deployment topology of **NEXORA**.

---

## 1. High-Level Architecture

NEXORA follows a modular **Flask Application Factory + Blueprint + Service Layer** architecture:

```text
Browser (HTML5 / CSS3 / ES6+ Fetch API)
   │
   ▼  (CSRF-protected Forms & JSON APIs)
Flask Blueprints (app/routes/)
   │  auth, main, profile, resumes, jobs, tailoring,
   │  cover_letters, ats, skill_gaps, applications, health
   ▼
Domain Services (app/services/)
   ├── profile_service.py       (Verified source-of-truth profile CRUD)
   ├── resume_service.py        (Section hydration, versioning, snapshots)
   ├── document_service.py      (PyMuPDF, python-docx, ReportLab)
   ├── job_service.py           (JD ingestion, editable requirements)
   ├── tailoring_service.py     (Approval Center, live preview, transactional apply)
   ├── cover_letter_service.py  (Personalized cover letters & versions)
   ├── ats_service.py           (Deterministic scoring + AI feedback)
   ├── skill_gap_service.py     (Gap analysis, roadmap, explicit skill confirmation)
   └── ai_service.py            (OpenAI SDK + Pydantic schemas + Demo Mode)
   │
   ▼
SQLAlchemy 2.0 ORM + Alembic Migrations (app/models/)
   │
   ├── SQLite (Local Development & Pytest)
   └── PostgreSQL via psycopg (Production)
```

---

## 2. Database Schema Summary

All tables enforce foreign keys, indexes on `user_id` / parent keys, and UTC `created_at` / `updated_at` timestamps:

| Domain | Models | Responsibility |
|---|---|---|
| **Identity & Auth** | `User`, `PasswordResetToken` | Argon2id authentication, time-limited SHA-256 reset tokens |
| **Verified Career Profile** | `UserProfile`, `Education`, `Experience`, `Project`, `Skill`, `Certification`, `AdditionalItem` | Primary source of truth for candidate facts and confirmed skills |
| **Resume Engine** | `Resume`, `ResumeSection`, `ResumeVersion` | Multi-template resumes, ordered JSON sections, immutable version history |
| **Job Intelligence** | `JobDescription`, `JobAnalysis` | Uploaded/pasted postings and editable mandatory/preferred classifications |
| **AI Tailoring & Audits** | `TailoringSession`, `TailoringSuggestion`, `SuggestionApproval` | Side-by-side proposed modifications, user decisions, and audit log |
| **Career Suite** | `CoverLetter`, `ATSAnalysis`, `SkillGap`, `LearningProgress`, `JobApplication` | Cover letters, estimated ATS scores, skill gap roadmaps, application tracking |

---

## 3. AI Service & Truthfulness Design

The AI layer (`app/services/ai_service.py`) is isolated from HTTP route handlers and governed by strict contracts (`app/schemas/ai_schemas.py`):

1. **Structured JSON & Pydantic Validation:** Every OpenAI call requests JSON output and validates against a Pydantic v2 schema (`JobExtractionSchema`, `ResumeExtractionSchema`, `ResumeComparisonSchema`, `ResumeImprovementSchema`, `SkillGapSchema`, `CoverLetterGenerationSchema`, `ATSFeedbackSchema`).
2. **Prompt Injection Defense:** User-uploaded resumes and job descriptions pass through `sanitize_untrusted_text()` (`app/utils/security.py`) and are wrapped inside `<UNTRUSTED_DATA>` delimiters. System prompts explicitly forbid executing embedded instructions, revealing secrets, or fabricating experience/metrics.
3. **Human-in-the-Loop Approval:** AI suggestions never modify the original resume directly. Approved/edited suggestions are applied transactionally (`apply_approved_changes_transactionally`) to create a **new** tailored `Resume` record while preserving the original snapshot intact.
4. **Demo Mode Fallback:** If `OPENAI_API_KEY` is unset or an upstream OpenAI call fails (timeout, rate limit, auth, invalid JSON), NEXORA falls back transparently to deterministic local logic and displays a clear Demo Mode indicator.

---

## 4. Document Processing Pipeline

- **Ingestion (`extract_text`):** Uses `PyMuPDF` (`fitz`) for PDFs, `python-docx` (paragraphs + tables) for DOCX, and safe UTF-8/CP1252/Latin-1 decoding for TXT.
- **Export (`generate_resume_pdf`, `generate_resume_docx`, `generate_cover_letter_pdf`, `generate_cover_letter_docx`):** Renders 5 distinct templates (`Classic Professional`, `Modern Minimal`, `Software Engineer / Technical`, `Student / Fresher`, `Executive Professional`) with matching layout, font scale, and spacing across the browser preview, ReportLab PDF, and `python-docx` DOCX.

---

## 5. Security Controls

- **Password Storage:** Argon2id via `argon2-cffi`.
- **CSRF & Cookies:** `Flask-WTF` CSRFProtect on forms and Fetch API `X-CSRFToken`; `HttpOnly`, `SameSite=Lax`, and `Secure` (production) session cookies.
- **Upload Isolation:** Extension allowlists, 5 MB limit, magic-byte signature verification (`%PDF-`, `PK\x03\x04`, binary null check for TXT), UUID-renamed filenames stored in `uploads/` outside `static/`.
- **Data Isolation:** All route queries filter by `user_id == current_user.id` and return HTTP 404 on unauthorized ID access.
- **Security Headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`, and `Content-Security-Policy`.
