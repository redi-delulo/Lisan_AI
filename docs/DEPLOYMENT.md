# Deployment (Railway)

One Railway project with three services:

| Service | Root directory | Config | Notes |
| --- | --- | --- | --- |
| **postgres** | — | Railway PostgreSQL | Provides `DATABASE_URL` |
| **backend** | `backend/` | `backend/railway.json` | Runs `alembic upgrade head` before each deploy; health check `/api/v1/health/ready` (database must answer). **Private networking only — no public domain.** |
| **web** | `/` | `railway.json` | Public domain; proxies `/api/v1/*` to the backend |

## Backend variables

| Variable | Value |
| --- | --- |
| `ENVIRONMENT` | `production` |
| `SECRET_KEY` | 48+ random characters (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) |
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` |
| `WEB_BASE_URL` | `https://<your web domain>` (used in email links) |
| `EMAIL_BACKEND` / `RESEND_API_KEY` / `EMAIL_FROM` | `resend` / key / verified sender |
| `GEMINI_API_KEY` (and/or `GROQ_API_KEY`, …) | Provider keys |
| `FORWARDED_ALLOW_IPS` | `fd12::/16` (Railway private network) |

The API refuses to start in production if `DATABASE_URL` is SQLite or the email backend is `console`.

## Web variables

| Variable | Value |
| --- | --- |
| `BACKEND_URL` | `http://${{backend.RAILWAY_PRIVATE_DOMAIN}}:${{backend.PORT}}` |

`BACKEND_URL` is read when the app is built, because Next.js fixes rewrites at build time. Redeploy the web service if it changes.

## First deploy

1. Create the services and set the variables above.
2. Deploy the backend. Migrations run automatically.
3. Create the first super admin from a Railway shell on the backend service: `python -m app.cli create-superadmin --email … --name "…"`. Then sign in and turn on 2-step verification on the Profile page; admin tools stay locked until you do.
4. Deploy the web service and open the public domain.
5. Run `python -m app.ops.preflight --stage staging` (or `production`) in the backend shell and fix every FAIL line.

Use a `staging` environment first; see [OPERATIONS.md](OPERATIONS.md) for staging, monitoring, backups and recovery,
and [LAUNCH_CHECKLIST.md](LAUNCH_CHECKLIST.md) for the go-live steps.

## Before going live

- Backups: turn on Railway PostgreSQL backups, set up the nightly off-site copies and do a restore drill (OPERATIONS.md §4).
- Email: verify the sending domain in Resend (SPF/DKIM).
- Run the security checklist in [SECURITY.md](SECURITY.md).

## Textbook uploads (Phase 5)

- `UPLOAD_DIR` — where uploaded files are stored. On Railway, attach a **volume** to the backend service and set `UPLOAD_DIR` to its mount path (for example `/data/uploads`); otherwise files are lost on redeploy.
- `MAX_UPLOAD_MB` — default 50.
- `CLAMAV_HOST` / `CLAMAV_PORT` — optional ClamAV daemon (e.g. a `clamav/clamav` service on Railway's private network, port 3310).
- `REQUIRE_MALWARE_SCAN=true` — reject uploads when no scanner is reachable. Recommended in production once ClamAV is running.

## Payments (Phase 8)

Backend variables: `CHAPA_SECRET_KEY`, `CHAPA_WEBHOOK_SECRET`, `API_BASE_URL` (public https URL of the API), `WEB_BASE_URL`.
In production the app refuses to start if a Chapa key is set without a webhook secret or with a non-https `API_BASE_URL`.
Chapa webhook URL: `https://<api-domain>/api/v1/payments/chapa/webhook`. See PAYMENTS.md.

## Weekly parent report (Phase 9)

Add a Railway Cron service using the backend image and variables. Schedule `0 6 * * 1`; command `python -m app.reports.weekly`. Safe to re-run (once per parent per week).

Lesson reminders: a Cron service, schedule `*/10 * * * *`, command `python -m app.ops.lesson_reminders`. About an hour before each confirmed tutor lesson, the tutor and the adult student (or a child's parent) get a "starts soon" notice by email, in Lisan and on their phones. Once per lesson; safe to re-run. On the 1st–3rd of each month the same job also reminds tutors once to write monthly reports. Admin → System warns if it stops running.

Video lessons (only if they are on): another Cron service, schedule `*/5 * * * *`, command `python -m app.ops.close_rooms`. It closes each lesson's video room on the call server when the room time is over (docs/VIDEO_LESSONS.md). Safe to re-run.

Daily study reminders: a second Cron service, schedule `5 * * * *` (every hour), command `python -m app.reports.reminders`. Each learner who turned reminders on gets at most one per day, at their chosen hour in their own time zone, only on days they have not learned yet. Safe to re-run.

## ffmpeg (Siltigna pronunciation)

The backend converts reviewers' recordings to MP3 with `ffmpeg`. `backend/railpack.json` adds it to the Railway image. If a build does not pick it up, set the service variable `RAILPACK_DEPLOY_APT_PACKAGES=ffmpeg`. Check with `GET /api/v1/siltigna/review/audio-status` (reviewers) → `{"available": true}`. Recordings are stored with the other uploads, so the uploads volume must be persistent.

## Shared rate limits (more than one backend server)

With one backend server nothing is needed. With two or more, add Redis (Railway: New → Database → Redis) and set the
backend variable `RATE_LIMIT_REDIS_URL` to its URL (for example `redis://default:PASSWORD@redis.railway.internal:6379/0`).
Sign-in, reset, upload and AI limits then add up across all servers. If Redis is unreachable, each server keeps
limiting on its own (logged), so sign-in keeps working.

## Content Security Policy

`middleware.ts` sets the website's policy with a new nonce for every page. Pages must stay server-rendered on
request (they are: the layout reads the language cookie). If a page is ever made static, its scripts would be blocked.


## Logs

The API writes one line per request with a request ID (`lisan.request`), so the start command turns off uvicorn's own
access log (`--no-access-log`). What to search for: OPERATIONS.md §3.
