# Security review — 2026-12-20 (release 1.0.0-rc26)

Scope: sign-in and accounts, payments and payouts, uploads and downloads, permissions on every endpoint, and
secrets in the repository. Method: code reading of each area, an automatic walk over all 205 API endpoints
(which ones need sign-in, which take an object id), scanners, and a test for every fix. Fixes were tested to
fail before the fix where that could be shown.

## Fixed in this release

| # | Area | Problem | Risk | Fix | Test |
|---|------|---------|------|-----|------|
| 1 | Sign-in, 2-step | A 2-step code could be used again within its ~90 seconds (on another device too). Someone who saw or phished a code could sign in with it. | Medium | Each code works once: the time step of the last used code is stored, and that code and older ones are refused. Migration 0024. | `test_mfa.py::test_a_code_cannot_be_replayed_even_on_another_device` |
| 2 | Bookings | Two students booking the same tutor time at the same moment could both succeed (check, then insert). | Medium | The tutor row is locked while checking and booking (PostgreSQL `FOR UPDATE`). | Real parallel requests on PostgreSQL: double booking seen without the lock, never with it (`test_two_students_cannot_book_the_same_time_at_the_same_moment`) |
| 3 | Payments | The Chapa callback, webhook and the student's page could settle the same payment at the same moment (double notices; a membership could be activated twice). | Medium | The payment row is locked while it is settled; it is only settled if still "initiated". | Existing payment tests; same lock pattern as #2 |
| 4 | Payouts | Two payout requests at the same moment could both pass the balance check. | Medium (finance checks payouts by hand) | Tutor row locked during the check. | Existing payout tests |
| 5 | Competitions | Two quick taps could start two tries of a one-try competition. | Low | Entry row locked when starting. | Existing competition tests |
| 6 | Downloads | A textbook title or tutor document name in Amharic or Arabic made the download fail with a server error (header encoding). | Low (availability) | File names go in the standard `filename*` form with an ASCII fallback; quotes and line breaks are removed so a name can never add a header. | `test_file_names_in_any_language_download_without_errors` (failed before the fix), `test_header_cannot_be_split_by_a_file_name` |
| 7 | Siltigna review | A reviewer could accept and approve a word they suggested themselves (no second person). | Low | Your own suggestion must be accepted and approved by someone else. | `test_reviewers_cannot_approve_their_own_siltigna` |
| 8 | Exams | Any content creator (now also school teachers) could change someone else's draft exam. | Low (drafts only; publishing needs an admin) | Only the author or a reviewer may change a draft exam. | `test_content_creators_cannot_change_someone_elses_draft_exam` |
| 9 | All endpoints | Very large request bodies were read in full before any check. | Low (disk/memory) | Bodies over 1 MB (JSON) or the upload limit + 1 MB (files) are refused with 413 before they are read, including streamed bodies. | `test_too_large_requests_are_refused_before_reading` |

## Checked and fine

- **Public endpoints**: only sign-up, sign-in, email verification, password reset, health, AI status, tutor listing, plans, the Siltigna guide, the signed audio link and the payment callback/webhook need no sign-in. All others check sign-in and a permission.
- **Object ids** (60 endpoints): each checks that the object belongs to the person or that they have the staff permission, and answers "not found" otherwise (no probing).
- **Sessions**: random tokens stored only as hashes; cookies HttpOnly, SameSite=Lax, Secure in production; CSRF token on every change; sessions ended on password change and reset.
- **Passwords and links**: generic sign-in error; per-account and per-address rate limits; reset links one-time, 1 hour, older links cancelled; same answer whether an email exists or not.
- **2-step**: required for staff; secrets encrypted at rest; recovery codes hashed and one-time; turning it off needs the password and a code.
- **Payments**: amount and currency come from the database and are re-checked with Chapa's verify API; webhook signature checked; duplicates become refunds.
- **Uploads**: types detected from content, not names; size limits; Word files checked for zip and XML bombs; photos re-encoded with metadata removed; audio converted by ffmpeg with fixed arguments; files stored under random names; downloads `nosniff` with a strict content policy.
- **Meeting links**: https only.
- **Client address**: X-Forwarded-For is trusted only for the configured number of proxy hops, so rate limits cannot be dodged with a fake header.
- **Website headers**: content policy (self only, no framing, no plugins), HSTS in production, nosniff, referrer policy, microphone only for this site.
- **Secrets**: no keys, `.env` files or private documents in the repository or its history (the only PDF in history is the 1 KB test book).
- **Scanners**: bandit (no medium or high findings), pip-audit (no known vulnerabilities), npm audit (0).

## Known limits (not fixed now)

- ~~Inline scripts~~ — fixed in rc27: a fresh nonce per page; inline scripts without it are blocked.
- ~~Rate limits in each server's memory~~ — fixed in rc27: set `RATE_LIMIT_REDIS_URL` to share them.
- **Styles** may still be inline (`style-src 'unsafe-inline'`): the app uses style attributes for bar heights and widths. Styles cannot run code.
- **Account lockout**: 5 wrong passwords in 15 minutes pause sign-in for that account; someone could do this on purpose to annoy a user (it does not reveal or change anything).
- **Sign-up says when an email is already registered** (needed so people know to sign in instead).
- **Payment provider's static signature header**: Chapa's `chapa-signature` is the same for every event; this is safe only because every event is re-checked with Chapa's verify API.

## Known advisory skipped in CI (2026-12-28)

- **CVE-2026-137940 (Pillow, `ImageMath`)**: no fixed Pillow release yet. Lisan never uses `ImageMath`; photo uploads are opened only as JPEG, PNG or WebP (`formats=` in `app/services/photos.py`), so other image readers never see an upload. The CI audit skips this one entry. **Remove the skip in `.github/workflows/ci.yml` and update Pillow as soon as a fixed version is released.**
