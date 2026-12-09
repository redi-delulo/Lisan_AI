# Changelog

## 0.2.0 — Phase 1: Foundation (2026-12-09)

### Added
- **FastAPI backend** (`backend/`): SQLAlchemy 2, Alembic migrations (SQLite locally, PostgreSQL in production), typed settings, production safety checks.
- **Real authentication**: signup, login and logout with Argon2id passwords and server-side sessions (HTTP-only cookies); CSRF protection; email verification; forgot, reset and change password; Bearer tokens for mobile.
- **Central RBAC**: all 12 roles from the master prompt, deny by default, permission dependencies, protection against self-escalation.
- **Audit log** for authentication, profile and administrative actions.
- **Admin portal**: users (search, roles, enable/disable) and audit log, all permission-checked.
- **AI tutor v2**: saved conversations and history; structured feedback; Gemini → Groq → OpenRouter → OpenAI fallback; output validation; usage records; per-minute and per-day limits; email verification required.
- **Web app redesign** after the supplied designs: new desktop and mobile navigation, home screen, Learn, Ethio School, Find Tutors, Pricing, About, Profile and Admin; loading, empty, error, success and "Coming soon" states.
- Self-hosted Inter, Noto Sans Ethiopic and Noto Sans Arabic fonts; RTL handling for Arabic.
- CI (GitHub Actions): backend tests, PostgreSQL migration check, web typecheck and build, npm audit.
- Railway config for the backend and web services.
- Documentation in `docs/`.

### Changed
- Next.js 14.2.14 → **15.5.29**, React 18 → **19**, plus Radix, lucide and PostCSS upgrades. `npm audit`: 14 advisories (3 critical) → **0**.
- `pub/` is now the single source for brand assets; `public/` copies are generated at build.
- Unknown URLs now return a real 404 instead of the welcome screen.

### Removed
- **Fake data**: invented tutors, ratings, lesson counts, streaks, bookings, admin statistics and the hard-coded demo chat.
- **Fake AI fallback**: canned replies and grammar questions shown as if the AI had written them.
- **`pages/api/language-tutor.ts`**: an unauthenticated, rate-unlimited Groq endpoint. Chat moved to the authenticated backend. Its vocabulary and grammar generators (never used by the UI) will return in the backend in Phase 3.
- Unused packages: `axios`, `groq`, `groq-sdk`, `framer-motion`.
- Duplicate asset copies (`public/pub/`, tracked `public/*`) and the unused Geist fonts.
