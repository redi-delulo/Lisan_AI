# Students, Guardians and Parental Controls

## Age rules at sign-up

Everyone gives a date of birth.

| Who | What happens |
| --- | --- |
| Student 18+ | `student` role, no restrictions |
| Student 13–17 | Must give a parent or guardian's email. Gets the `child_student` role. The account works, but **the AI tutor is blocked until the guardian approves.** |
| Child under 13 | Cannot sign up alone. A parent creates the account from **My Family**. |
| Parent | Must be 18+ |

The age limits are settings: `MIN_SELF_SIGNUP_AGE=13` and `ADULT_AGE=18`.

## Two ways a guardian link is made

1. **Parent-created account** (`consent_method = parent_created`). A verified parent creates the child with a **username** and password; no email is needed. Creating the account is the guardian's consent, and the link is active straight away.
2. **Guardian invite** (`consent_method = guardian_invite`). A 13–17-year-old signs up, and a one-time link valid for 7 days is emailed to the guardian. The guardian signs in with a **parent account whose verified email matches the invited address**, then approves. Sending a new invite cancels the old one.

## Controls (`parent_controls`), enforced on the backend

| Control | Default | Enforced |
| --- | --- | --- |
| AI tutor on/off | On | Creating conversations and sending messages |
| AI messages per day | 30 | Counted from midnight in the child's time zone |
| Allowed hours | Any time | `HH:MM`–`HH:MM` in the child's time zone; can cross midnight |
| Approve human tutors | On | Stored now, used in Phase 7 |
| Approve paid bookings | On | Stored now, used in Phase 8 |

The student-wide limits (10 per minute, 200 per day) still apply. Students see a plain message saying which rule stopped them.

## Guardian powers and protections

- Guardians can see each linked child's AI conversations. Every view is audited (`family.child_conversation_viewed`), and students are told in the Help Center.
- **Re-authentication:** changing controls, resetting a child's password or unlinking needs the password entered in the last 10 minutes. Signing in counts as entering it; otherwise `POST /auth/reauth`.
- Parents who created an account can reset the child's password, which signs the child out everywhere. Invited teens manage their own password.
- A parent who is the only guardian of an account they created can't unlink it, so the child isn't left without a guardian.
- Children can't change their date of birth, role or controls. Public profiles do not exist yet; when they come, child data stays hidden.
- Every family action is written to the audit log.

## 2-step verification

- Time-based codes (TOTP) from any authenticator app, plus 8 one-time recovery codes.
- The secret is encrypted with a key derived from `SECRET_KEY`.
- **Required for staff:** admin, finance and support permissions return 403 until it is on, and staff can't turn it off.
- Recommended for parents in the UI.

## Legal review needed before launch

These controls follow master prompt §6–7. They have **not** been reviewed by a lawyer. Before launch, check with counsel in each target market:
- Ethiopia's data protection proclamation; COPPA if serving US children under 13; GDPR-K for EU users.
- Whether email-based consent counts as verifiable parental consent there.
- Data retention for minors.
- The terms of each AI provider. Gemini's terms forbid apps likely to be used by under-18s; see `AI_PROVIDER_INTEGRATION.md`.
