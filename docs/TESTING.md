# Testing

## Backend — `cd backend && python -m pytest -q`

The tests build a fresh SQLite database with the real Alembic migrations. AI providers are replaced with deterministic fakes.

| File | Covers |
| --- | --- |
| `tests/test_auth.py` | Signup, HTTP-only cookie, privileged-role rejection, weak and duplicate passwords, login/logout, identical errors for unknown email and wrong password, login rate limit, CSRF enforcement, mobile bearer tokens, single-use verification, password reset (no enumeration, sessions revoked, token reuse), change password, own-profile updates, unauthenticated rejection |
| `tests/test_rbac.py` | Deny-by-default matrix, all roles present, reviewer/finance separation, student blocked from admin, platform admin vs admin-role limits, no self-escalation, deactivation revokes sessions, no passwords in the audit log |
| `tests/test_family.py` | Age rules (under 13, teen needs guardian email, minor can't be a parent), teen blocked until consent, invite single-use and email-matched, parent-created child with username login, parent activity view (audited), other parents get 404, students blocked from family routes, re-auth required, AI off, daily limit and allowed hours enforced, child can't change controls, password reset revokes child sessions, unlink rules, invite resend supersedes old link |
| `tests/test_mfa.py` | Secret and recovery codes not stored in plain text, sign-in needs a code, pending session limited, recovery code single-use, staff need 2-step for admin and can't turn it off, students can turn it off with password and code |
| `tests/test_admin_ai.py` | Providers seeded and listed with no secrets; students and staff without 2-step blocked; allowing minors needs confirmation and is audited; selector rules (enabled, key, minors, daily limit, priority, per-workload model); cost estimate; admin test call; usage aggregation |
| `tests/test_practice.py` | Vocabulary set; grammar answer hidden until answered, scored once, deterministically; invalid item falls through to the next provider; another user can't answer; topic can't carry instructions; practice counts toward the parent's daily limit; minors told clearly when no provider is approved |
| `tests/test_siltigna.py` | Parsers on synthetic fixtures (senses, sub-entries, wrapped braces and examples, see-also, booklet pages); Ethiopic homophone folding; idempotent import; **nothing visible until approved and licensed**; licence needs admin, a permission reference and a recent password; reviewers can't license; reject needs a comment; edits version and reset approval; students blocked from review; suggestions (consent required, children blocked, community entries, corrections into the queue); flashcards, proverbs and quiz; **AI gets only approved references and invalid citations are dropped** |
| `tests/test_eval.py` | Evaluation checks behave correctly; runner summary |
| `tests/live/` | Real provider calls; skipped unless `LIVE_AI_TESTS=1` |
| `tests/test_ai.py` | Unverified users blocked, structured feedback saved, history sent, provider fallback with usage records, honest 503 when every provider fails or none is configured, cross-user conversation isolation (404), Siltigna blocked, per-minute rate limit, oversized input |

Set `TEST_DATABASE_URL=postgresql://…` to run the same suite on PostgreSQL. CI runs it on both SQLite and **PostgreSQL 16**, and also checks that migrations apply, roll back and re-apply. Result: 81 passed, 4 live tests skipped, on SQLite and PostgreSQL 16.

## Web — `npm run typecheck && npm run build`

## End-to-end smoke test (manual, Phase 1)

Ran Playwright against the real web app and API, with no AI keys configured. Result: 14/14 passed.
- No fake statistics on the home screen.
- Signup leads to email verification; verifying works.
- The home screen shows "Welcome back".
- The AI tutor shows an honest "not available" error and keeps the typed text.
- A student can't open the admin portal.
- Profile changes save.
- No horizontal overflow on mobile `/home`, `/ai-tutor` and `/school`.
- The mobile nav reads exactly Home · Learn · School · Chat · Profile.
- After sign-out, the profile page asks you to sign in.

Turning this into a committed Playwright suite in CI is planned for Phase 10.

## End-to-end, Phase 2 (manual)

Parent signs up and verifies, adds a child, saves controls, turns on 2-step (recovery codes shown). The child signs in with a username and reaches the AI tutor. A 15-year-old signs up and sees "waiting for guardian". A 10-year-old is told to ask a parent. The parent signs in again with a 2-step code, approves the invite, and the teen is unlocked. No mobile overflow on `/family` and `/help`. Result: **12/12 passed**. The Phase 1 smoke test was re-run: **14/14 passed**.

## End-to-end, Phase 3 (manual, with a local OpenAI-compatible stub via `OPENAI_BASE_URL`)

The AI reply and correction render in chat. Vocabulary cards show and flip. The grammar quiz explains a wrong answer. Admin is locked until 2-step is on. The providers tab lists 4 providers with no secrets and shows the Gemini warning. The test call succeeds. The usage report shows chat and practice rows. No mobile overflow on `/practice` and `/admin`. Result: **11/11 passed**.

## End-to-end, Phase 4 (manual)

The real importer ran on the supplied PDFs into a local test database (never committed): 13,144 lexicon records and 3,080 proverbs, all unreviewed and unlicensed; re-running added 0. Then:
- The learner sees "being prepared".
- The reviewer approves 6 words; they stay hidden while unlicensed, and the reviewer can't license.
- The admin (with 2-step) records a test licence, and the learner sees the checked words.
- Word cards and the quiz work, a suggestion is sent and the reviewer sees it, and Siltigna can be chosen in the AI tutor.
- No mobile overflow.

Result: **12/12 passed**.

## Not yet covered

- Live tests against real AI providers (needs keys; Phase 3).
- Accessibility audit (axe) and performance budgets (Phase 10).

## Phase 5

`tests/test_school.py` covers upload validation (bad signatures, PDF JavaScript, DOCX macros), chapter proposals, review, the licence gate, publishing, student visibility, lessons review and grounded answers (invented page labels dropped). Test PDFs/DOCX are generated in `tests/files.py`; no real textbook is used.

## Phase 6

`tests/test_exams.py` (15 tests): invalid questions, review by someone else, publish gate, answers hidden until submit, server marking incl. normalised short answers, other users get 404, server time limit, locking/retiring, AI drafts with invented pages rejected, chapter practice, progress, parent view, UTC timestamps.

## Phase 7

`tests/test_marketplace.py` (8 tests): application rules (18+, time zone, languages, documents, availability, background check for minors, children blocked), private documents and audit, approve/self-verify, listing privacy, booking life-cycle (clashes, notice, subject, self-booking, meeting links, completion, reviews), availability in the tutor's time zone, cancel and request caps, child + guardian approval flow, suspension.

## Phase 8

`tests/test_payments.py` (9 tests) uses the real Chapa adapter against a mocked HTTP transport: split maths, payments off without keys, checkout body, forged/unsigned webhooks refused, verify-only settlement, idempotency, wrong amount, return-page check, refund rules and finance, late cancel and tutor cancel, earnings/payout/account privacy and audit, parent pays for child, unpaid lesson expiry and late payment refund.
The browser test uses a local Chapa stand-in (`CHAPA_BASE_URL=http://127.0.0.1:8098/v1`); http checkout links are only accepted when the API base itself is 127.0.0.1.
