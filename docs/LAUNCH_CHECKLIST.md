# Launch checklist (go-live)

Updated for 1.0.0-rc52. Work top to bottom. ✅ = done and tested in the repository. ☐ = needs you (an account, a key,
a decision) or a real deployment. A staging copy runs on Railway without keys (section 3).

Related guides: [DEPLOYMENT.md](DEPLOYMENT.md) (services and variables), [OPERATIONS.md](OPERATIONS.md) (staging,
monitoring, backups, recovery), [PUSH_NOTIFICATIONS.md](PUSH_NOTIFICATIONS.md), [PAYMENTS.md](PAYMENTS.md),
[AI_PROVIDERS.md](AI_PROVIDERS.md), [SECURITY_REVIEW.md](SECURITY_REVIEW.md).

## 1. Ready in the code ✅

- Backend: about 300 tests pass on SQLite and on PostgreSQL with Redis (a few live-AI tests are skipped without keys).
  Database changes 0001–0039 go up, down and up again cleanly on both.
- Website: type-check, production build, translation check (English, Amharic, Arabic) and browser tests pass.
- App: `flutter analyze` clean, 61 app tests pass, browser tests of the app against the real API pass.
- Security review done (docs/SECURITY_REVIEW.md); strict website security policy; shared rate limits with Redis.
- Operations tools: pre-launch check (`python -m app.ops.preflight`), request log with request IDs, background job
  records, backup and restore-drill scripts (tested on PostgreSQL).
- CI runs backend, website, app and dependency-audit jobs.

## 2. Accounts and decisions ☐ (you)

- [x] Hosting: Railway (decided 2026-12-29). Everything below assumes Railway.
- [ ] Domain name, and who receives support email.
- [ ] Company legal name and contact email for the Privacy Policy, Terms and store listings.
- [ ] Resend account with your sending domain verified (SPF/DKIM).
- [ ] Chapa account: test keys for staging, live keys for production.
- [x] AI provider: Gemini, adults only (decided 2026-12-29; the code never uses it for under-18s). Set a monthly budget. Later, for children: a provider whose terms allow them (AI_PROVIDERS.md).
- [ ] Firebase project, only if phone notifications should work at launch (PUSH_NOTIFICATIONS.md).
- [ ] Video lessons: a Lisan key pair on the MeliQ call server, and optionally a LiveKit Cloud project as backup (VIDEO_LESSONS.md).
- [ ] Password manager entry for every secret, especially `SECRET_KEY`.
- [x] Merge `phase-1-foundation` into `main` (pull request #27).
- [ ] Store forms: paste the answers in STORE_SUBMISSION.md (Play foreground-service declaration, Data safety, App Store review notes).

## 3. Staging ☐

Until there is a Resend key, staging may run with `EMAIL_BACKEND=console` and `DEPLOYMENT_STAGE=staging`: emails
(and their sign-up links) are written to the backend log, and the pre-launch check only warns. Production refuses it.

1. Create the Railway project with a `staging` environment: Postgres, Redis (optional), backend (with a volume at
   `/data`), web, and cron services: reminders hourly, weekly report Mondays, lesson reminders every 10 minutes, and (with video lessons) closing lesson rooms every 5 minutes. Details: DEPLOYMENT.md.
2. Set the variables, using the Chapa **test** key and a staging domain.
3. Deploy. Create the first super admin (`python -m app.cli create-superadmin ...`) and turn on 2-step verification.
4. Run `python -m app.ops.preflight --stage staging` until there are no FAIL lines. Decide each WARN.
5. Test on staging with test accounts (section 5).
6. Do a restore drill on staging (OPERATIONS.md §4) and write down the time it took.

## 4. Production ☐

1. Make the `production` environment from staging and change what must differ: its own database, `SECRET_KEY`,
   domain, Chapa **live** key, AI budget.
2. Turn on Railway Postgres backups (and point-in-time recovery if your plan has it). Set up the nightly off-site
   copies (`ops/backup_db.sh`, `ops/backup_uploads.sh`).
3. Add an outside uptime monitor on the website and the sign-in page.
4. Run `python -m app.ops.preflight --stage production`: no FAIL lines.
5. After the first sign-ins, check visitor IPs in Admin → Audit log and set `TRUSTED_PROXY_HOPS` (DEPLOYMENT.md).
6. Set up the Chapa webhook URL in the Chapa dashboard: `https://<domain>/api/v1/payments/chapa/webhook`.

## 5. Tests on the real servers ☐ (staging first, then a short check on production)

- [ ] Sign up, verify email, sign in: website and app. Parent creates a child; guardian invite email arrives.
- [ ] AI tutor answers an adult; a child account gets an answer only from a provider approved for children.
- [ ] Payment: one plan and one lesson with Chapa (test on staging; one small real payment on production, then refund).
- [ ] Tutor flow: application, approval, booking, guardian approval for a child, lesson link, payout request.
- [ ] Class: teacher creates a class, child asks to join, parent allows, homework appears in the parent's week.
- [ ] Notices: bell on the website; study reminder arrives at the chosen hour (check the cron service ran); a lesson reminder arrives about an hour before a paid test lesson.
- [ ] Video lesson: tutor and student see and hear each other, on a computer and a phone (one on mobile data); a parent joins their child's lesson; mute, camera and leave work (VIDEO_LESSONS.md §4).
- [ ] Phone notification arrives (only if Firebase is set up).
- [ ] iPhone screen sharing (optional): App Group, the `com.meliqtech.lisanAi.broadcast` app ID and profiles, then `IOS_SCREEN_SHARE=true` in Codemagic (docs/VIDEO_LESSONS.md → iPhone and iPad). Try it on a real iPhone in a lesson before turning it on for release builds.
- [ ] Google Play Console → App content → Foreground service permissions: declare the microphone, camera and media projection types for video lessons ("Lesson in progress" while a user is in a live lesson; media projection only while they share their screen), with a short screen recording.
- [ ] Upload a licensed test file; check malware scanning if ClamAV is on.
- [ ] Language switch: English, Amharic, Arabic (right-to-left) on the website and the app.
- [ ] `python -m app.reports.weekly --dry-run` shows sensible reports.

## 6. Legal and content ☐ (you)

- [ ] Lawyer review of `/privacy` and `/terms`; fill in the [bracketed] parts; set `LEGAL_REVIEWED = true` in
      `components/screens/legal.tsx`.
- [ ] Native-speaker review of the Amharic and Arabic texts (website, app, phone notifications, Siltigna prompts).
- [ ] Siltigna: only reviewed and licensed data is published. Create reviewer accounts for Siltigna speakers.
- [ ] Textbooks: upload only books you have permission to publish, and record each licence honestly.

## 7. App stores ☐ (you)

- [ ] Confirm the app IDs before the first upload (they can't change later): iOS `com.meliqtech.lisanAi`,
      Android `com.meliqtech.lisan_ai`.
- [ ] Codemagic: App Store Connect integration, `lisan_production` and `lisan_android_signing` groups, `API_BASE_URL`
      and `WEB_BASE_URL` pointing to production. Check that a build with the new Firebase and audio packages passes.
- [ ] Store listings: screenshots, description, privacy policy URL, support email.
- [ ] Children: Apple age rating and Kids Category decision; Google Play Families Policy and data safety form.
      Declare: account data, learning activity, AI chat text, payments through Chapa, push token (if used).
- [ ] Account deletion: in the app at Profile → Delete my account ✅; give the stores the `/privacy` URL.

## 8. Launch day ☐

1. Take a backup (or note the point-in-time) right before.
2. Deploy production from the version that passed staging. Run the pre-launch check.
3. Do the short production checks from section 5.
4. Open sign-ups; watch the logs for `WARNING lisan.request` and `Unhandled error` for the first hours.
5. Release the apps in the stores (or to testers first).

## 9. First week ☐

- [ ] Every day: logs, Admin dashboard (sign-ups, AI cost), Finance, the pre-launch check's job lines.
- [ ] Check backups were made and copied off Railway.
- [ ] Read user reports and support email; fix the top problems first.
- [ ] Monthly from then on: restore drill, dependency updates, review of admin accounts and their 2-step status.
