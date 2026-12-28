# Operations: staging, monitoring, backups, recovery

How to run Lisan safely once it is online. The launch steps themselves are in [LAUNCH_CHECKLIST.md](LAUNCH_CHECKLIST.md);
service setup is in [DEPLOYMENT.md](DEPLOYMENT.md).

## 1. Staging

Staging is a full copy of the setup with its own database, used to try every release before production.

- **How:** in Railway, a second environment in the same project. Create `staging` first, test it, then make
  production from it: `railway environment new production --duplicate staging` (or the other way round later).
  Each environment has its own services, variables and database.
- **Settings that must differ from production:**
  - `ENVIRONMENT=production` on staging too, so staging runs with the same safety checks.
  - Its own `DATABASE_URL` (its own Postgres), its own `SECRET_KEY`, its own domain (for example `staging.<your domain>`).
  - Chapa **test** key only (`CHASECK_TEST-...`). The pre-launch check fails if staging has the live key.
  - An AI provider with a small daily limit (Admin → AI providers), so tests can't run up a bill.
- **Data:** never copy production data into staging; it holds children's information. Use test accounts made on
  staging, with names that say "Test".
- **Releases:** staging deploys from the working branch; production deploys only what passed on staging.

## 2. Pre-launch check

In the backend service's shell:

```
python -m app.ops.preflight --stage staging      # or --stage production
```

It checks the production settings, the https addresses, email, payments (test key on staging, live key on production),
phone notifications, Redis, uploads volume, ffmpeg, malware scanning, visitor-address setting, the database and its
version, a super admin with 2-step verification, AI providers (adults and under-18s), and the background jobs.
FAIL lines must be fixed; WARN lines are decisions or features not set up yet. It changes nothing and prints no secrets.
Run it before launch, after changing variables, and after any big release.

The same list is in the website at **Admin → System** for platform admins and super admins (permission
`system:read`), in English, Amharic and Arabic, with the background jobs' last runs. Set `DEPLOYMENT_STAGE=staging`
on staging so the page checks the staging rules (the default is `production`).

## 3. Monitoring

**Health checks**

- `GET /api/v1/health/ready`: the database answers (Railway uses it before sending traffic to a new deploy).
- `GET /api/v1/health`: the API process is running.
- Add an outside uptime monitor (any service that checks a URL every minute and emails or texts you) on the public
  website `/` and on the login page. Railway's own checks only run during a deploy.

**Logs** (Railway → service → Logs). Every request has one line with a request ID, method, path, status and time:

```
INFO lisan.request rid=3f9c1a7b2e4d5f60 GET /api/v1/notices 200 12ms
```

The ID is also in the `X-Request-ID` response header. Search for:

| Search | Means |
| --- | --- |
| `WARNING lisan.request` | a server error (5xx) or a slow request (` SLOW`, over 2 s) |
| `Unhandled error` | a bug; the line has the request ID |
| `Notice email failed` / `lisan.mail` errors | email delivery problems (check Resend) |
| `lisan.push` warnings | phone notification problems (check Firebase) |
| `Redis` warnings in `lisan.rate_limit` | Redis down; each server is limiting on its own |

Set Railway alerts or log alerts on the first two if your plan has them.

**Background jobs.** Each run of the study-reminder job (hourly) and the weekly report job (Mondays) is recorded
(`job_runs` table). The pre-launch check shows "late" or "last run failed" when a job stopped. A failing job also
exits with an error, so the cron service shows it red.

**Weekly look (10 minutes):** Admin → System, Admin dashboard (sign-ups, AI use and cost, payments), Finance (payouts to send,
refunds to send), Siltigna review queue, the pre-launch check.

## 4. Backups

Use more than one layer:

1. **Railway Postgres backups.** In the Postgres service, turn on scheduled volume backups and, if available on your
   plan, point-in-time recovery (restore to any minute in the last weeks). Check your plan's limits.
2. **Your own copies, off Railway.** Every night:
   - `DATABASE_URL=... BACKUP_DIR=/backups ./ops/backup_db.sh` (checked dump, `.sha256`, keeps 14)
   - `UPLOAD_DIR=/data/uploads BACKUP_DIR=/backups ./ops/backup_uploads.sh` (textbooks, documents, photos, recordings)
   - Copy the files to a different provider or an offline disk. A backup only on the same server is lost with it.
3. **Secrets, in a password manager:** all service variables, especially `SECRET_KEY`. 2-step secrets and payout
   account numbers in the database are encrypted with it; a restore without it can't read them.

**Restore drill: before launch and then every month.** Make an empty scratch database and run:

```
RESTORE_URL=postgresql://.../lisan_restore_test ./ops/restore_drill.sh /backups/lisan-<date>.dump
```

It checks the file, refuses the live database and any database that is not empty, restores, and prints the database
version and row counts. Write down the date and how long it took. Delete the scratch database afterwards.

## 5. Restore after a problem

1. Stop writes: in Railway, stop the web service and scale the backend to 0, so nothing changes during the restore.
2. Choose the point: Railway point-in-time recovery (best: lose minutes) or the newest good backup file.
3. Restore into a **new** database, not over the old one. Railway: restore the backup / PITR to a new volume.
   File: `pg_restore --no-owner --no-privileges --dbname=<new database> <file>`.
4. Point the backend's `DATABASE_URL` to it. Keep the same `SECRET_KEY`.
5. Start the backend. Migrations run first; the database version in the restored copy can be older, which is fine.
6. Run the pre-launch check and sign in to check. Payments made after the backup point are not in the restored
   database: find them in Chapa's dashboard by date, then refund them or give the plan or lesson by hand, and tell
   those people. Sign-ups and notices after that point are lost too; say so in your message to users.
7. Keep the old database until you are sure, then delete it.

## 6. Rolling back a bad release

- In Railway → backend (or web) → Deployments, redeploy the previous good deployment.
- Database changes are written to only add things, so older code usually runs on a newer database. Do **not** run
  `alembic downgrade` on production without a fresh backup; downgrades can drop columns and data.
- Before a release that includes a database change, take a backup (`ops/backup_db.sh`) or note the PITR time.

## 7. If something goes wrong

- **Site down:** check Railway status, then the backend logs and `/api/v1/health/ready`. Redeploy the last good version.
- **Payments:** Chapa's dashboard is the source of truth. Admin → Finance lists payments, payouts to send and
  refunds to send.
- **Suspected break-in or leaked key:** rotate the key at its provider (Resend, Chapa, AI, Firebase) and update the
  variable. For a leaked password: reset it (a reset signs that account out everywhere), or disable the account in
  Admin → Users (also signs it out). Never
  rotate `SECRET_KEY` without a plan: encrypted 2-step secrets and payout numbers depend on it.
- **Personal data exposed:** write down what, when and who was affected, and get legal advice the same day about
  telling users and the authorities.
