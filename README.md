# Lisan AI Tutor

**Learn Smarter. Practice More. Achieve More.**

Lisan AI Tutor is a learning platform for Ethiopian students in Grades 1–12. Students practise English, Arabic, Amharic and Siltigna with an AI tutor. They can also study school subjects, prepare for exams and book verified human tutors for video lessons. The website and the mobile app are both available in English, Amharic (አማርኛ) and Arabic (العربية).

> **Status: release candidate 1.0.0-rc55. Everything is built and tested, but it has not been launched yet.**
> Before going live it still needs a hosting choice, AI and payment keys, a review of the translations by native speakers and a lawyer's review of the legal pages. See [docs/LAUNCH_CHECKLIST.md](docs/LAUNCH_CHECKLIST.md).
> Features that need a missing key say **"unavailable"** instead of showing invented data. Every release is listed in [docs/CHANGELOG.md](docs/CHANGELOG.md).

## What works today

### For students

| Feature | Notes |
| --- | --- |
| AI tutor | Explains in English, Amharic or Arabic and gives structured feedback. You can speak to it and it reads answers aloud. Conversations are saved. It switches to a backup provider if one fails. Daily limits depend on your plan |
| Practice | Vocabulary, grammar quizzes, listening practice, streaks and badges. Answers are checked on the server |
| Ethio School | Reviewed and licensed textbooks for Grades 1–12. You can ask questions about each chapter |
| Exam preparation | A reviewed question bank, quizzes, timed mock exams, chapter practice, progress tracking, a study plan that picks each day's practice from your results, and certificates for passed mock exams and long learning streaks that anyone can check ([details](docs/EXAM_PREPARATION.md)) |
| Siltigna | Dictionary, proverbs, sounds and spelling, pronunciation and quizzes. AI answers use only entries a reviewer has approved ([details](docs/SILTIGNA_DATA_INTEGRATION.md)) |
| Competitions and classrooms | Competitions, and classes run by teachers with reports |
| Plans | Free, Standard, Premium and Platinum (0 / 100 / 200 / 300 Birr), paid with Chapa ([details](docs/PAYMENTS.md)) |
| Offline | Learning in the app works without internet, and the website works offline too ([details](docs/OFFLINE_WEBSITE.md)) |
| Notices | Notices in the app and phone notifications, such as daily study reminders and lesson reminders ([details](docs/PUSH_NOTIFICATIONS.md)) |

### Tutor marketplace

| Feature | Notes |
| --- | --- |
| Verified tutors | Tutors apply and have their documents checked, and their pages show badges for what was checked. They set weekly hours, time off and extra free times. They can add an intro video, reply to ratings and offer new students a first-lesson discount or a trial lesson |
| Booking | One-off and weekly lessons, lesson packages, group lessons with waiting lists, gift lessons, saved tutors, search filters and "Book again". A guardian approves lessons for children |
| Video lessons | Video calls with a whiteboard and screen sharing (from the website, Android and iPhone), run on a self-hosted LiveKit server ([details](docs/VIDEO_LESSONS.md)) |
| Around the lesson | Private lesson notes, messages with tutors (with reporting), homework that is handed in and marked, lesson files and worksheets, lesson reports, ratings, reminders and calendar export. Lessons can be moved if both sides agree, and a full refund if the tutor doesn't come (tutors can dispute it, and finance staff decide) |
| Money | The tutor gets 75 % and Lisan 25 %. Refunds, tutor payouts, earnings by month with a yearly statement, a finance dashboard, discount codes and invite-a-friend rewards ([details](docs/TEACHER_MARKETPLACE.md)) |

### Families, safety and administration

| Feature | Notes |
| --- | --- |
| Accounts | Argon2id passwords, sessions in HTTP-only cookies, CSRF protection, email verification, password reset, 2-step verification (required for staff) |
| Children and guardians | Age rules at sign-up and guardian consent by email. Parents can create child accounts, use the My Family portal and get a weekly report. Parental controls are enforced on the server ([details](docs/PARENTAL_CONTROLS.md)) |
| Your data | Export or delete your account. Students and guardians decide what is shared. Privacy policy and terms are built in |
| Roles and permissions | 12 roles. Everything is denied unless allowed, and every check runs on the server ([matrix](docs/RBAC_PERMISSION_MATRIX.md)) |
| Admin portal | Users and roles, audit log, AI provider settings and budgets, content review, finance, reported messages, charts and system status ([details](docs/ADMIN_AND_REPORTS.md)) |
| Translations | All screens, server messages and the Help Center in three languages, plus a review sheet for native speakers ([details](docs/TRANSLATIONS.md)) |

## Repository layout

```
app/, components/, lib/   Next.js 15 website (React 19, Tailwind)
pub/                      Brand assets (copied to public/ at build)
scripts/                  Translation, Help Center and review-sheet tools
backend/                  FastAPI + SQLAlchemy 2 + Alembic API
  app/api/                HTTP routes
  app/rbac/               Roles, permissions and checks
  app/ai/                 AI provider adapters and tutor logic
  app/i18n/               Server message translations
  alembic/                Database migrations (0001–0041)
  tests/                  pytest suite
mobile/                   Flutter app for iOS and Android
docs/                     Architecture, security, API and process documents
```

## Quick start (local)

You need Python 3.12+, Node 20+ (22 recommended) and PostgreSQL. SQLite also works for development. Flutter is only needed for the app.

```bash
# 1. Backend API (http://127.0.0.1:8000)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env              # add AI, Chapa and LiveKit keys here only (never commit them)
alembic upgrade head
python -m app.cli create-superadmin --email you@example.com --name "Your Name"
uvicorn app.main:app --reload

# 2. Website (http://localhost:3000), in a second terminal
cd ..
npm install
cp .env.example .env.local
npm run dev

# 3. Mobile app (optional)
cd mobile && flutter pub get && flutter run
```

In development, verification and reset emails are printed in the backend terminal. Features whose keys are missing show "unavailable".

Full details: [docs/DEVELOPMENT_SETUP.md](docs/DEVELOPMENT_SETUP.md).

## Tests

```bash
cd backend && python -m pytest -q      # API tests (SQLite; set TEST_DATABASE_URL to use PostgreSQL)
npm run typecheck && npm run build     # website
node scripts/i18n-check.mjs            # every website text is translated
cd mobile && flutter analyze && flutter test
```

CI runs the backend, website, mobile and security-audit checks on every push. Browser tests are described in [docs/TESTING.md](docs/TESTING.md).

## Data and licences

This repository is public. Copyrighted sources such as dictionaries, proverb collections and commercial textbooks are **never** committed. Siltigna data and textbooks go live only after they have been licensed and reviewed. See [docs/SILTIGNA_SOURCES.md](docs/SILTIGNA_SOURCES.md).

## Documentation

[Architecture](docs/ARCHITECTURE.md) · [Development setup](docs/DEVELOPMENT_SETUP.md) · [API reference](docs/API_REFERENCE.md) · [Database schema](docs/DATABASE_SCHEMA.md) · [RBAC matrix](docs/RBAC_PERMISSION_MATRIX.md) · [Parental controls](docs/PARENTAL_CONTROLS.md) · [Security](docs/SECURITY.md) · [AI providers](docs/AI_PROVIDER_INTEGRATION.md) · [Payments](docs/PAYMENTS.md) · [Tutor marketplace](docs/TEACHER_MARKETPLACE.md) · [Video lessons](docs/VIDEO_LESSONS.md) · [Exam preparation](docs/EXAM_PREPARATION.md) · [Siltigna data](docs/SILTIGNA_DATA_INTEGRATION.md) · [Translations](docs/TRANSLATIONS.md) · [UI design system](docs/UI_DESIGN_SYSTEM.md) · [Testing](docs/TESTING.md) · [Deployment](docs/DEPLOYMENT.md) · [Operations](docs/OPERATIONS.md) · [Launch checklist](docs/LAUNCH_CHECKLIST.md) · [Changelog](docs/CHANGELOG.md)
