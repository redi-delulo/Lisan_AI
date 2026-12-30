# Security

## Controls in place (Phase 1)

| Threat | Control | Where |
| --- | --- | --- |
| Password theft | Argon2id hashing with automatic re-hash; minimum 10 characters, letters and numbers | `core/security.py` |
| Session theft or fixation | New random 256-bit token at every login; only its SHA-256 is stored; HTTP-only, `SameSite=Lax`, `Secure` in production; revoked on logout, password change or reset, and account disable | `api/auth.py`, `rbac/deps.py` |
| CSRF | Per-session token. Cookie-authenticated POST, PATCH and DELETE must send `X-CSRF-Token`, compared in constant time. Bearer clients are exempt. | `rbac/deps.py` |
| Broken access control / privilege escalation | Deny-by-default permission matrix; `require_permission` on every protected route; sign-up accepts only `student` or `parent`; administrative roles need `roles:assign_admin`; nobody can change their own roles | `rbac/` |
| IDOR / BOLA | Non-guessable UUIDs; ownership checks; other users' records return 404 | `api/ai.py`, `api/users.py` |
| Account enumeration | Same error for an unknown email and a wrong password; forgot-password always gives the same answer; dummy hash equalises timing | `api/auth.py` |
| Brute force and abuse | Rate limits on login (per email and IP), signup, password reset, resend-verification and AI messages; daily AI cap per user | `core/rate_limit.py` |
| AI cost abuse | Signed-in, email-verified users only; 2,000-character input cap; limits per minute and per day; every provider call logged in `ai_usage_records` | `api/ai.py` |
| Prompt injection | System prompt treats student text as learning input; output must pass a strict schema; replies are rendered as text, never HTML | `ai/tutor.py`, `components/screens/chat.tsx` |
| AI providers unsuitable for children | Per-provider "allow under-18s" switch, off by default, needs a terms confirmation; minors are never routed to other providers | `ai/registry.py` |
| AI budget overrun | Per-provider daily request and monthly token limits; cost estimates per call | `ai/registry.py`, Admin → AI usage |
| Fake AI output | No canned "AI" fallback: if every provider fails, the user gets an honest 503 | `ai/tutor.py` |
| SQL injection | SQLAlchemy parameterised queries only | — |
| XSS | React escaping; no `dangerouslySetInnerHTML`; `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy` | `next.config.mjs`, `main.py` |
| Open redirect | `?next=` accepts relative paths only | `screens/auth.tsx` |
| Secret exposure | AI keys live only in backend env vars; never sent to clients or logged; the old browser-facing Groq route was removed | `core/config.py` |
| Error leakage | Generic 500 message; validation errors never echo submitted values | `main.py` |
| Unsafe production config | Startup fails if production uses SQLite or the console mailer | `Settings.validate_for_production` |
| Vulnerable dependencies | `npm audit` = 0 vulnerabilities at release; CI fails on high or critical | `.github/workflows/ci.yml` |
| Weak admin accounts | TOTP 2-step verification, required for every staff permission; staff can't turn it off; secret encrypted at rest; one-time recovery codes | `services/mfa.py`, `rbac/deps.py` |
| Child safety | Age rules, guardian consent, backend-enforced controls, re-auth for sensitive changes, link-scoped parent access | `services/family.py`, `api/family.py` — see PARENTAL_CONTROLS.md |
| Accountability | Audit log for signup, login, failed login, logout, password events, profile changes, role changes and account enable/disable | `services/audit.py` |

## Deployment requirements

- Keep the FastAPI service on Railway's **private network**. Only the web service should reach it.
- Set `FORWARDED_ALLOW_IPS` to the private network range (e.g. `fd12::/16`) so rate limits see real client IPs and the IP can't be spoofed.
- `ENVIRONMENT=production` turns on Secure cookies and hides `/api/docs`.
- Set `SECRET_KEY` to a long random value. The API won't start in production without one. Changing it makes existing 2-step secrets unreadable, so affected users would need to set up 2-step again.

## Known gaps (planned)

| Gap | Phase |
| --- | --- |
| Rate-limit store in Redis for multi-instance deployments | 10 |
| Content-Security-Policy header with nonces | 10 |
| File upload validation (type, signature, size, malware scan) | 5 (with textbook upload) |
| Data retention jobs (expired sessions and tokens, old usage records) | 10 |
| Backup and restore runbook | 10 |

## File uploads (Phase 5)

- Type is checked by file signature, not the name. Only PDF, DOCX and plain text are accepted.
- PDFs containing `/JavaScript`, `/JS`, `/Launch`, `/EmbeddedFile` or `/OpenAction` with script are rejected. DOCX with `vbaProject.bin` (macros) is rejected.
- Optional ClamAV scan (`CLAMAV_HOST`); `REQUIRE_MALWARE_SCAN` makes it mandatory. Unscanned files are marked `not_scanned` in the workspace.
- Stored under random keys outside the web root; display names are sanitised. Students download only via an authorised endpoint and only when the licence allows it.
- Unlicensed or unpublished textbooks are never shown to students or used by the AI.

## Marketplace (Phase 7)

- Tutor documents are private: served only to verifiers (`tutors:verify`, which needs staff 2-step verification), with `Cache-Control: no-store`, a sandboxing CSP and `nosniff`; every view is audit-logged.
- Only approved tutors are listed; children only see tutors cleared after an accepted background check; a child's request is hidden from the tutor until a guardian approves.
- Tutors see a student's first name only. Meeting links must be `https://` and open with `noopener noreferrer nofollow`.
- Booking abuse limits: 5 pending requests per student, 10 per hour; no double-booking.

## Payments (Phase 8)

- Secret key and webhook secret live only in backend environment variables.
- Webhooks: HMAC-SHA256 checked with constant-time comparison (`x-chapa-signature` over the raw body, or `chapa-signature`); bodies over 64 KB refused. Even a valid webhook only triggers a server-side verify call — the amount, currency and status from Chapa's verify API decide.
- Return links and callbacks are never trusted on their own.
- Payout account numbers are encrypted at rest, masked everywhere, revealed only to finance (audit-logged); changes need the password and trigger an email.
- Finance actions need `finance:manage` + staff 2-step verification; nobody processes their own payout; every money action is audit-logged.

## Launch hardening (Phase 10)

- Web: Content-Security-Policy (self only; no third-party scripts, frames or connections), HSTS in production, `X-Frame-Options: DENY`, `nosniff`, strict referrer policy.
- API: `TRUSTED_PROXY_HOPS` decides how many X-Forwarded-For entries to trust; entries further left (which a client can forge) are ignored.
- Mobile: token only in Keychain/Keystore, removed on 401 and sign-out; no secrets in the app; payments happen on Chapa's own page.
- Rate limits are in memory: run one backend replica until a shared store (e.g. Redis) is added.

## Account deletion

Deletion requires the password and typing DELETE, and is audit-logged. Identity documents are removed from storage; AI usage cost rows lose the user link; payment and payout rows keep amounts and references without personal data (payout account numbers are wiped).
