# SkillSyncAI

> A full-stack student profile and career-readiness platform with resume-aware AI assistance.

SkillSyncAI lets users manage academic profiles, skills, projects, and certifications, upload a PDF resume, and ask questions grounded in that document.

## Capabilities

- Account registration and password-based login with JWT authentication.
- Student profile, skills, projects, and certification management.
- PDF resume upload and metadata management.
- Resume question answering using retrieval-augmented generation (RAG).
- Google Gemini integration with optional OpenRouter fallback.
- FastAPI Swagger UI and ReDoc documentation.
- React web client built with Vite.

**Project status:** An actively developed portfolio application. This README does not claim production hardening or successful test/build status without a corresponding run.

## Technology

| Layer | Implementation |
|---|---|
| Web client | React 19, Vite 8, Axios, Material UI, React Bootstrap |
| API | Python, FastAPI, Uvicorn |
| Persistence | PostgreSQL, SQLAlchemy |
| Validation | Pydantic v2 |
| Authentication | JWT, password hashing, Google authentication dependencies |
| AI / retrieval | LangChain, Google Gemini, optional OpenRouter, Chroma integration |
| PDF processing | PyPDF |
| Deployment | Render Blueprint (render.yaml) |

## Architecture

1. The React client sends requests to FastAPI.
2. FastAPI validates requests and applies authentication dependencies.
3. SQLAlchemy reads and writes user, student, and related profile records.
4. Resume analysis retrieves passages from the authenticated student's stored PDF and sends grounded context to the configured language model.

## Repository layout

    .
    ├── ai/                    # LLM initialization and document/RAG utilities
    ├── auth/                  # Password hashing and JWT helpers
    ├── database/              # SQLAlchemy engine and sessions
    ├── frontend/frontend/     # React + Vite application
    ├── models/                # SQLAlchemy models
    ├── routes/                # FastAPI route modules
    ├── schemas/               # Pydantic schemas
    ├── tests/                 # Backend tests
    ├── main.py                # FastAPI entry point
    ├── bootstrap_admin.py     # One-time initial administrator provisioning
    ├── requirements.txt
    ├── pyproject.toml
    ├── render.yaml
    └── README.md

## Prerequisites

- Python 3.12 or newer (pyproject.toml).
- Node.js 22 or newer (the CI pipeline uses Node 22 with Vite 8) and npm.
- PostgreSQL.
- Gemini API key for AI resume features; OpenRouter is optional.

## Local setup

### Environment configuration

The application reads environment files from component directories. Create these files locally before starting the API.

database/.env
    DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/skillsyncai

auth/.env
    SECRET_KEY=replace-with-a-long-random-secret
    ALGORITHM=HS256
    ACCESS_TOKEN_EXPIRE_MINUTES=30

ai/.env
    GEMINI_API_KEY=your-gemini-api-key
    OPENROUTER_API_KEY=your-openrouter-api-key

The AI module also recognizes GOOGLE_API_KEY. Never commit real environment files or credentials.

### Backend

From the repository root:

    python -m venv .venv
    # macOS / Linux
    source .venv/bin/activate
    # Windows PowerShell
    # .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    uvicorn main:app --reload --host 127.0.0.1 --port 8000

- API root: http://localhost:8000/
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Create the first administrator

The admin registration API intentionally requires an existing administrator, so it cannot create the first admin account. After configuring `DATABASE_URL` and the JWT settings above, run this command once from the repository root on a trusted server shell:

    python bootstrap_admin.py

The existing `bootstrap_admin.py` command prompts for the administrator name, email, and password (minimum 12 characters), confirms the password, stores only its password hash, and refuses to run if an administrator already exists. Do not expose this bootstrap operation as a public HTTP endpoint. Once the first administrator exists, use the authenticated `POST /admin/register` endpoint to add further administrators.

### Frontend

In a second terminal:

    cd frontend/frontend
    npm ci
    npm run dev

Vite normally serves the client at http://localhost:5173. Before starting it, copy `frontend/frontend/.env.example` to `frontend/frontend/.env.local`; set `VITE_API_URL=http://127.0.0.1:8000` for local development. In Render, set the static frontend service's `VITE_API_URL` to the deployed API origin. The frontend package declares dev, build, lint, and preview scripts.

## API areas

| Prefix | Responsibility |
|---|---|
| /auth | Registration, login, token verification, current user |
| /ai | AI assistant endpoints |
| /students | Student profile operations |
| /skills | Skill management |
| /certifications | Certification management |
| /projects | Project management |
| /resume | PDF upload and resume-grounded question answering |
| /assesment | Assessment endpoints |
| /admin | Administrative endpoints |

The live OpenAPI schema at /docs is the source of truth for methods, parameters, and request/response models.

Assessment routes are mounted under `/assesment`: only administrators can create assessments, and newly created assessments are immediately available to authenticated users (there is no separate draft/publish state). Authenticated users can list assessments, read questions without receiving the answer key, and submit answers. Grading returns a score but does not currently persist a per-user attempt or result.

## Tests and quality checks

Backend tests are in `tests/`. Test fixtures configure an in-memory SQLite database, while normal application execution expects `DATABASE_URL` to be configured.

    pip install -r requirements-dev.txt
    python -m pytest -q

Frontend checks:

    cd frontend/frontend
    npm ci
    npm run lint
    npm run build

GitHub Actions validates backend tests and frontend dependency security audit, lint, and production build. Check the workflow run associated with the exact commit or pull request being reviewed for its current result; historical run counts, warning totals, and vulnerability counts are intentionally not repeated here because they can change as dependencies and code evolve.

## Deployment

render.yaml defines a Render API service, static frontend, and PostgreSQL database. Configure the required environment variables and AI credentials before deployment. The security-fix branch reads comma-separated explicit frontend origins from CORS_ORIGINS while retaining the known local and existing demo origins; ensure the deployed static-site origin is included in that setting.

### Database migrations

The API currently calls SQLAlchemy `Base.metadata.create_all()` during application startup. This creates missing tables but does not apply schema changes to tables that already exist. Alembic migrations are therefore an explicit, one-off deployment operation; they are intentionally not run automatically by every web-service instance.

For a Render database, open the API service Shell (or run the equivalent command in a controlled environment with the same `DATABASE_URL`) and execute from the repository root:

```bash
python -c "from database.database import engine; from models.basemodel import Base; Base.metadata.create_all(bind=engine)"
alembic upgrade head
```

Run this once per database after deploying a release that introduces migrations, and before relying on the new schema behavior. The first command preserves the application's existing table-bootstrap behavior for a fresh database; the second applies outstanding revisions. Back up production data first. If a migration reports conflicting administrator email identities, stop and resolve those duplicates deliberately before retrying; the migration does not delete or select accounts automatically. Do not put database credentials in command arguments, logs, or source control.

## Security and operational notes

- Keep database credentials, JWT signing keys, and AI keys out of source control.
- Use a unique, high-entropy SECRET_KEY outside local development.
- Send JWTs only in the `Authorization: Bearer` header; authentication tokens in query strings are rejected to avoid leakage through URLs and access logs.
- Configure CORS_ORIGINS with the exact deployed frontend origin; wildcard origins are intentionally ignored because credentialed CORS is enabled.
- Verify ownership checks for every student-owned resource.
- Student-owned profile, skill, certification, project, and resume operations must continue enforcing ownership checks; keep these authorization boundaries covered by backend tests when routes change.
- Resume PDF uploads and replacements are limited to 10 MB and checked for a PDF signature; define retention/deletion policies and test limits at the hosting layer.
- Never expose real student resumes or personal information in public screenshots, fixtures, or logs.
- Add rate limits, structured logging, dependency scanning, and production-grade migrations before public production use.

## Roadmap

- Consolidate environment configuration and publish a safe .env.example.
- Test authentication, role checks, and ownership boundaries across all route groups.
- Define resume retention/deletion policies and improve AI provider failure handling.
- Expand CI with API integration tests and frontend end-to-end coverage.
- Publish privacy-safe screenshots and a reproducible demo walkthrough.

## License

No root-level license file was identified during this review. Contact the repository owner before reusing or redistributing the code.
