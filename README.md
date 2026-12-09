# Lisan AI Tutor

**Learn Smarter. Practice More. Achieve More.**

Lisan AI Tutor is a multilingual learning platform. Students practise English, Arabic and Amharic with an AI tutor. Over the coming phases they will also study Ethiopian school subjects (Grades 1–12), prepare for exams, learn Siltigna, and book verified human tutors.

> **Status: Phases 1–10 are done — release candidate. See [docs/LAUNCH_CHECKLIST.md](docs/LAUNCH_CHECKLIST.md) for what is left before going live.** Accounts, sign-in with 2-step verification, permissions, audit logging, the AI tutor with saved conversations, guardian consent, child accounts, parental controls, reviewed Siltigna data and Ethio School textbooks (upload → review → licence → publish → ask) and exam preparation (reviewed question bank, quizzes, timed mock exams, chapter practice, progress) and the verified tutor marketplace (applications, document checks, availability, bookings with guardian approval, reviews) and lesson payments with Chapa (25 %/75 % split, refunds, tutor payouts, finance dashboard) work end to end.
> Screens for later modules are marked **"Coming soon"** and show no invented data. See [docs/CHANGELOG.md](docs/CHANGELOG.md) and [docs/REPOSITORY_AUDIT.md](docs/REPOSITORY_AUDIT.md).

## What works today

| Feature | Notes |
| --- | --- |
| Sign up / sign in / sign out | Argon2id passwords, server-side sessions in HTTP-only cookies, CSRF protection |
| Email verification and password reset | Single-use, expiring links; signing in again revokes old sessions |
| Roles and permissions (RBAC) | 12 roles, deny by default, all checks on the backend ([matrix](docs/RBAC_PERMISSION_MATRIX.md)) |
| Students and guardians | Age rules at sign-up, guardian consent by email, parent-created child accounts (username sign-in), My Family portal, parental controls enforced on the server ([details](docs/PARENTAL_CONTROLS.md)) |
| 2-step verification | Authenticator-app codes and recovery codes; required for staff |
| AI administration | Provider settings, fallback order, per-provider "allowed for under-18s" switch, budgets, cost estimates, test calls, usage report |
| Practice | Vocabulary builder and grammar quiz (server-checked answers); read-aloud on the device |
| AI quality | Multilingual evaluation suite: `python -m app.eval.run` |
| Siltigna | Dictionary and proverbs importer, licence gate, reviewer workspace, native-speaker suggestions, learner page (search, cards, proverbs, quiz), AI answers grounded only in approved entries ([details](docs/SILTIGNA_DATA_INTEGRATION.md)) |
| Admin portal | Search users, grant or remove roles, enable or disable accounts, read the audit log |
| AI tutor | English, Arabic and Amharic practice with explanations in English, Amharic or Arabic. Gives structured feedback (correction, explanation, tip, follow-up question), saves history, falls back between Gemini, Groq, OpenRouter and OpenAI, and enforces rate and daily limits |
| Responsive web app | Desktop navbar and mobile bottom navigation, matching `docs/design/` |
| Mobile API | Bearer-token login for the upcoming Flutter app |

## Repository layout

```
app/, components/, lib/   Next.js 15 web app (React 19, Tailwind)
pub/                      Brand assets — source of truth (copied to public/ at build)
backend/                  FastAPI + SQLAlchemy 2 + Alembic API
  app/api/                HTTP routes (auth, me, admin, ai)
  app/rbac/               Central role/permission matrix and checks
  app/ai/                 AI provider adapters and tutor logic
  alembic/                Database migrations
  tests/                  pytest suite
mobile/                   Flutter app (Phase 9)
docs/                     Architecture, security, API and process documentation
```

## Quick start (local)

Requirements: Python 3.12+, Node 20+ (22 recommended).

```bash
# 1. Backend API (http://127.0.0.1:8000)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env              # add at least one AI provider key to use the tutor
alembic upgrade head
python -m app.cli create-superadmin --email you@example.com --name "Your Name"
uvicorn app.main:app --reload

# 2. Web app (http://localhost:3000), in a second terminal
cd ..
npm install
cp .env.example .env.local
npm run dev
```

In development, verification and reset emails are printed in the backend terminal.

Full details: [docs/DEVELOPMENT_SETUP.md](docs/DEVELOPMENT_SETUP.md).

## Tests

```bash
cd backend && python -m pytest -q     # API, auth, RBAC, AI (mocked providers)
npm run typecheck && npm run build    # web app
```

## Documentation

[Architecture](docs/ARCHITECTURE.md) · [Development setup](docs/DEVELOPMENT_SETUP.md) · [API reference](docs/API_REFERENCE.md) · [RBAC matrix](docs/RBAC_PERMISSION_MATRIX.md) · [Parental controls](docs/PARENTAL_CONTROLS.md) · [Security](docs/SECURITY.md) · [AI providers](docs/AI_PROVIDER_INTEGRATION.md) · [Siltigna data](docs/SILTIGNA_DATA_INTEGRATION.md) · [UI design system](docs/UI_DESIGN_SYSTEM.md) · [Testing](docs/TESTING.md) · [Deployment](docs/DEPLOYMENT.md) · [Changelog](docs/CHANGELOG.md)
