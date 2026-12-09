# Admin console, safety reports and progress reports (Phase 9)

## Admin → Overview (`reports:read`)

Counts from real records for the last 7, 30 or 90 days:

- **Needs attention:** open safety reports, tutor applications waiting, and (with `finance:read`) payouts and refunds to send.
- **People:** total accounts, new accounts (with a per-day chart), active learners (anyone who used the AI tutor, practice or a quiz), and students / parents / tutors.
- **Learning:** AI messages, practice sets, AI cost estimate, quizzes finished, average quiz score, published textbooks, approved questions, published exams.
- **Tutors:** live tutors, lesson requests, completed lessons, average rating (visible reviews only).
- **Money:** shown only with `finance:read` — received, Lisan's 25 % lesson share, membership income, active paid plans.

## Safety reports (`moderation:manage`)

- Every signed-in user, children included, can report:
  - a tutor ("Report this tutor" on the profile)
  - a review
  - an AI answer ("Report answer" in chat; only your own conversations)
- Reasons: unsafe, inappropriate, asked to talk or pay outside Lisan, harassment, wrong information, spam, other.
- One open report per person per item, and 20 reports a day.
- Moderators see the reported content, the reporter, and an **under 18** label for reports from children. Their options:
  - hide a review
  - open tutor verification (to suspend the tutor)
  - mark the report handled
  - mark it as needing no action

  A note is always required, and other open reports about the same item close at the same time. Every action is audit-logged.
- Roles: `platform_admin`, `super_admin` and `support_agent`. All are staff roles, so 2-step verification is required.

## Learner progress report

- `/progress` ("My progress"): 7 or 30 days — active days, daily activity chart, AI messages, practice sets (with correct answers), quiz averages by subject, strongest subject, subject that needs practice, completed tutor lessons.
- Parents: Family → child → **Weekly report** (first tab).

## Weekly email to parents

```
python -m app.reports.weekly            # send
python -m app.reports.weekly --dry-run  # print only
```

- **Who gets it:** each parent with a verified email who has active child links, one email covering all their children.
- **Duplicates:** at most one email per parent per ISO week; the audit log records each one, so running the command twice is safe.
- **Turning it off:** parents switch off "Weekly report email" on their Profile page.
- **Railway:** add a Cron service using the backend image, schedule `0 6 * * 1` (Monday 06:00 UTC = 09:00 Addis Ababa), command `python -m app.reports.weekly`, with the same environment variables as the backend.

## Not included yet

- School and class reports: there are no classes or school organisations yet.
- CSV export.
- Automatic actions on reports, such as auto-hiding after several reports.
- Reports on lesson chat, because there is no messaging.
