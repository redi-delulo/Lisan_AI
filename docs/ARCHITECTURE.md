# Architecture

```
 Browser ──HTTPS──▶ Next.js web app (Railway service "web")
                      │  /api/v1/*  rewrite (same origin → first-party cookies)
                      ▼
                    FastAPI API (Railway service "backend", private network)
                      │ SQLAlchemy 2
                      ▼
                    PostgreSQL (Railway)          AI providers (server-side keys)
                                                  Gemini · Groq · OpenRouter · OpenAI
 Flutter app ──HTTPS + Bearer token──▶ FastAPI API (Phase 9)
```

## Decisions

| Decision | Why |
| --- | --- |
| FastAPI backend, separate from Next.js | Matches the master prompt's stack. Python suits AI, RAG and data work. The Flutter app shares the same API. |
| Next.js proxies `/api/v1/*` | One origin for the browser, so session cookies are first-party and `SameSite=Lax`, with no CORS. The backend can stay on Railway's private network. |
| Opaque server-side sessions (not JWT) | Instant revocation on logout, password change or account disable. Only a SHA-256 hash of each token is stored. |
| UUID string primary keys | IDs can't be guessed or enumerated, and they work on both SQLite and PostgreSQL. |
| Central RBAC matrix in code, synced to tables | One reviewable source of truth that is also visible in the database. |
| AI provider adapters over raw HTTPS (`httpx`) | No SDK lock-in. Every provider is held to one validated output schema. Easy to mock in tests. |
| SQLite locally, PostgreSQL in production | The prompt allows this. Alembic migrations use naming conventions and batch mode so they run on both. |

## Backend modules

| Path | Responsibility |
| --- | --- |
| `app/core/config.py` | Typed settings from the environment; refuses unsafe production config |
| `app/core/security.py` | Argon2id hashing, token generation and hashing, password rules |
| `app/core/rate_limit.py` | Sliding-window limiter (in-process; swap for Redis when scaled out) |
| `app/models/` | `users`, `profiles`, `user_sessions`, `auth_tokens`, `roles`, `permissions`, `role_permissions`, `user_roles`, `audit_logs`, `ai_conversations`, `ai_messages`, `ai_usage_records` |
| `app/rbac/permissions.py` | Role → permission matrix (single source of truth) |
| `app/rbac/deps.py` | `current_auth`, `require_permission(...)`, CSRF check |
| `app/api/` | Routes: `auth`, `me`, `admin`, `ai` |
| `app/ai/` | Provider adapters, tutor prompt, output validation, fallback |
| `app/services/` | Audit logging, email |

## Web app modules

| Path | Responsibility |
| --- | --- |
| `lib/api.ts` | Typed API client; adds the CSRF header |
| `components/auth-provider.tsx` | Session state for the whole app |
| `components/shell.tsx` | Navbar, bottom nav, cards, and loading/empty/error/success/"coming soon" states |
| `components/screens/*` | Screens (home, learn, school, tutors, pricing, about, auth, chat, profile, admin) |
| `lib/routes.ts` | Allowed URL segments; anything else returns 404 |

## Data model (Phase 1)

See [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md).
