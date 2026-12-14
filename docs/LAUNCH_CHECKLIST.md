# Launch checklist (Phase 10)

Work top to bottom. Items marked ✅ were done and tested in the repository; ☐ items need you (accounts, keys, decisions) or a real deployment.

## 1. Code and tests ✅

- Backend: 140 tests pass on SQLite and PostgreSQL (4 live-AI tests are skipped without keys).
- Web: type-check and production build pass; browser tests for every phase pass, including with the new security headers.
- Mobile: `flutter analyze` is clean and 5 tests pass. The browser preview was tested against the real API (sign in, plan, tutors, booking, lessons).
- Dependencies: `npm audit` and `pip-audit` show no known vulnerabilities.
- CI runs the backend, web, mobile and audit jobs on every push.

## 2. Railway (web + API + PostgreSQL) ☐

1. Create a project with three services:
   - **PostgreSQL**
   - **backend**: root directory `backend/`, using `backend/railway.json`
   - **web**: repository root, using `railway.json`
2. **Backend variables:**
   - `ENVIRONMENT=production`
   - `DATABASE_URL` (a reference to Postgres)
   - `SECRET_KEY`: a long random value. **Never change it**, because 2-step verification secrets and payout account numbers are encrypted with it.
   - `EMAIL_BACKEND=resend`, `RESEND_API_KEY`, `EMAIL_FROM`
   - `WEB_BASE_URL`, `API_BASE_URL`
   - `CORS_ORIGINS`: leave empty. The web reaches the API through its own proxy, and the mobile app doesn't need CORS.
   - AI keys: read `docs/AI_PROVIDERS.md` first. Gemini does not allow apps used by under-18s, so use `GROQ_API_KEY` or `OPENAI_API_KEY`.
   - `CHAPA_SECRET_KEY`, `CHAPA_WEBHOOK_SECRET`
   - `UPLOAD_DIR=/data/uploads`, with a **volume** mounted at `/data`.
   - Optional: `CLAMAV_HOST` and `REQUIRE_MALWARE_SCAN=true`
3. **Web variables:** `BACKEND_URL=http://<backend private domain>:<port>`
4. **Health check:** Railway calls `/api/v1/health/ready`, which also checks the database. Migrations run before each deploy (`alembic upgrade head`).
5. **Cron service** for the weekly parent report: `python -m app.reports.weekly`, schedule `0 6 * * 1`.
6. **Replicas: run one backend replica for now.** Rate limits are kept in memory; more replicas would need a shared store such as Redis.
7. **Visitor IP check (important):** after the first deploy, sign in once on the website and once from the app. Then open Admin → Audit log and look at the IP recorded for each sign-in.
   - If it shows Railway's internal address instead of yours, set `TRUSTED_PROXY_HOPS`.
   - Usually 1 is right when the app calls the API directly, and 2 when requests go through the website's proxy.
   - Redeploy and check again until both show your real address.
   - Until this is right, per-IP limits (20 sign-ups an hour per address) count every visitor as one.
8. **Domains:** add custom domains. The web gets HSTS automatically in production.

## 3. First real checks after deploy ☐

- Sign up, verify the email and sign in on both the website and the app.
- Give a staff account a role and turn on 2-step verification.
- In Admin → AI providers, turn on a provider, run its test call, and confirm "AI tutor available".
- Make one Chapa **test** payment for a lesson and one for a plan. Check that Finance shows them and the webhook arrived (backend logs).
- Upload one test textbook PDF. Check processing, then delete it if it isn't licensed.
- Run `python -m app.reports.weekly --dry-run` in the Railway shell.

## 4. Mobile store release ☐

- Codemagic: set the App Store Connect integration name, the `lisan_production` and `lisan_android_signing` groups (see `codemagic.yaml`), then push tag `mobile-v1.0.0`.
- **Bundle IDs:** iOS `com.meliqtech.lisanAi`, Android `com.meliqtech.lisan_ai`. Confirm these are what you want **before** the first upload, because they can't be changed afterwards.
- **Store listings:** screenshots, description, a privacy policy URL, and a support email.
- **Store questionnaires** (the app has children's accounts):
  - Apple: age rating and the Kids Category decision.
  - Google Play: Families Policy and data safety form.
  - Declare what's collected: account data, learning activity, AI chat text, payments through Chapa.

## 5. Legal and content (your decisions) ☐

- **Privacy policy and terms of use:** drafts are at `/privacy` and `/terms`, written from how the software actually works. Before launch:
  - Have a lawyer review them.
  - Fill in the [bracketed] company name, contact email, date and the liability/governing-law section.
  - Set `LEGAL_REVIEWED = true` in `components/screens/legal.tsx` to remove the draft notice.
- **Account deletion:** in-app deletion is done ✅. Give the stores the URL `/privacy`, and say that deletion is at Profile → Delete my account.
- **AI for under-18s:** Gemini's API terms don't allow apps likely to be used by under-18s. Keep `allow_minor_users` off for Gemini, and only switch it on for a provider whose terms allow children.
- **Licences:** only upload textbooks and Siltigna data you have permission to publish. The licence gates enforce this, but someone has to record each licence honestly.
- **Platinum price:** 300 Birr (confirmed by the owner on 2026-12-10; migration 0016).
