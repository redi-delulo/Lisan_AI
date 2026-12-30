# Development Setup

## Requirements

- Python 3.12+ (3.13 also tested)
- Node.js 20+ (22 recommended)
- Optional: PostgreSQL 16 to test against the production database engine

## Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head                                     # creates lisan_dev.db and seeds roles
python -m app.cli create-superadmin --email you@example.com --name "Your Name"   # prompts for a password
uvicorn app.main:app --reload                            # http://127.0.0.1:8000/api/docs
```

- **To use the AI tutor locally**, set at least one provider key in `backend/.env`, for example `GEMINI_API_KEY`.
- **Emails** (verification and reset links) are printed in the uvicorn terminal while `EMAIL_BACKEND=console`.
- **To use PostgreSQL locally**, set `DATABASE_URL=postgresql://user:pass@localhost:5432/lisan` and run `alembic upgrade head`.

### New migration

```bash
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

After changing `app/rbac/permissions.py`, run `python -m app.cli sync-rbac` and update `docs/RBAC_PERMISSION_MATRIX.md`.

## Web app

```bash
npm install
cp .env.example .env.local        # BACKEND_URL=http://127.0.0.1:8000
npm run dev                       # http://localhost:3000 (copies pub/ → public/ first)
```

## Useful commands

| Command | What it does |
| --- | --- |
| `npm run typecheck` | TypeScript check |
| `npm run build` | Production build |
| `npm run sync:assets` | Copy `pub/` assets into `public/` |
| `python -m pytest -q` (in backend) | Backend tests |
| `python -m app.cli sync-rbac` | Update role and permission tables |
