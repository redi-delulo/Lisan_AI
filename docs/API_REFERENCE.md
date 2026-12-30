# API Reference (v1)

Base path: `/api/v1`. In development, interactive docs are at `http://127.0.0.1:8000/api/docs` (they are turned off in production).

**Authentication**
- Web: the `lisan_session` HTTP-only cookie. Every non-GET request must send `X-CSRF-Token` with the value of the `lisan_csrf` cookie.
- Mobile: sign in with `"client": "mobile"` and send `Authorization: Bearer <access_token>`. No CSRF header is needed.

**Errors** come back as `{"detail": "<plain-language message>"}`. Status codes: 401 not signed in, 403 not allowed, 404 not found (also used for other users' records), 409 conflict, 422 invalid input, 429 too many requests, 503 AI unavailable.

## Auth

| Method | Path | Body | Notes |
| --- | --- | --- | --- |
| POST | `/auth/signup` | `full_name, email, password, role (student\|parent), date_of_birth, guardian_email?, grade_level?, preferred_language, learning_language, time_zone` | 201. Under 13 → 422. 13–17 → `child_student` and a guardian invite is sent. Parents must be 18+. |
| POST | `/auth/login` | `login` (email or username), `password, client (web\|mobile)` | Same error for an unknown account or wrong password. If 2-step is on, the session is `mfa_pending` until `/auth/mfa/verify`. |
| POST | `/auth/logout` | — | Revokes the current session |
| GET | `/auth/me` | — | `{user, csrf_token}` |
| POST | `/auth/verify-email` | `token` | Single use, 48 h |
| POST | `/auth/resend-verification` | — | Max 3 per hour |
| POST | `/auth/forgot-password` | `email` | Always 202 with the same message |
| POST | `/auth/reset-password` | `token, new_password` | Single use, 1 h. Revokes all sessions. |
| POST | `/auth/change-password` | `current_password, new_password` | Revokes your other sessions |
| POST | `/auth/reauth` | `password` | Confirms the password for sensitive changes (valid 10 min) |
| POST | `/auth/mfa/setup` | — | Returns `secret`, `otpauth_uri`, `qr_svg_data_uri` |
| POST | `/auth/mfa/enable` | `code` | Returns 8 one-time `recovery_codes` (shown once) |
| POST | `/auth/mfa/verify` | `code` (app code or recovery code) | Completes a `mfa_pending` sign-in |
| POST | `/auth/mfa/disable` | `password, code` | Not allowed for staff |

A 403 with header `X-Reauth-Required: 1` means "call `/auth/reauth`, then retry". A 403 with `X-MFA-Setup-Required: 1` means "turn on 2-step verification".

## Family

Needs `family:manage` (parents), a verified email, and an **active link** to the child; anything else returns 404. 🔒 = also needs a recent `/auth/reauth`.

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/family/children` | Linked children with controls and 7-day activity |
| POST | `/family/children` | `full_name, username, password, date_of_birth (age 3–17), grade_level?, preferred_language, learning_language` |
| POST | `/family/invites/accept` | `token`. The parent's verified email must match the invited address. |
| GET | `/family/children/{id}` | |
| PATCH | `/family/children/{id}/controls` 🔒 | `ai_chat_enabled, daily_ai_messages (0–200), allowed_start, allowed_end (HH:MM, both or neither), require_tutor_approval, require_booking_approval, clear_hours` |
| POST | `/family/children/{id}/password` 🔒 | Parent-created accounts only; revokes the child's sessions |
| POST | `/family/children/{id}/unlink` 🔒 | Not allowed if you are the only guardian of an account you created |
| GET | `/family/children/{id}/conversations` | |
| GET | `/family/children/{id}/conversations/{cid}/messages` | Audited |
| POST | `/family/guardian-invite` | Student side: `guardian_email`. For under-18 students without an active guardian; 3 per hour. |

## Account

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/me` | `profile:read_own` |
| PATCH | `/me/profile` | `profile:update_own`. Fields: `full_name, preferred_language, learning_language, proficiency_level, country, time_zone`. Unknown fields are rejected. |

## AI tutor

All routes need `ai:chat` and a verified email (for creating and sending).

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/ai/status` | `{"available": bool}`: whether any AI provider is configured. Reveals no names or keys. |
| POST | `/ai/conversations` | `learning_language, explanation_language (en\|ar\|am), level`. `sil` returns 409 until reviewed Siltigna content exists. |
| GET | `/ai/conversations` | Your conversations, newest first |
| GET | `/ai/conversations/{id}/messages` | Your conversation only, otherwise 404 |
| POST | `/ai/conversations/{id}/messages` | `content` (max 2,000 characters). Returns `[user_message, assistant_message]`; `assistant_message.feedback` holds `correction, explanation, tip, follow_up_question, language, feedback_type`. Limited per minute and per day. 503 if every provider fails. |

## AI practice

Same access rules as the AI tutor: `ai:chat`, verified email (or guardian-created child), guardian consent and controls for minors, per-minute and daily limits.

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/ai/practice/vocabulary` | `language (en\|ar\|am), explanation_language, level, topic?` (60 chars, letters only). Returns `{id, words[{word, meaning, example, part_of_speech}], ai_generated}` |
| POST | `/ai/practice/grammar` | Same body. Returns `{id, question, options, topic}`; the answer is **not** included |
| POST | `/ai/practice/{id}/answer` | `choice` (must be one of the options). Returns `{correct, answer, explanation}`. Only once per question; owner only |
| GET | `/ai/practice/summary?days=30` | `{grammar_answered, grammar_correct, vocabulary_sets}` |

## Siltigna

Learner endpoints need sign-in and return **published** content only (approved and licensed). They allow 120 requests per minute.

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/siltigna/status` | `{published_entries, published_words, published_proverbs, tutoring_available}` |
| GET | `/siltigna/search?q=&type=` | Homophone-folded search in Siltigna, Amharic or verified English |
| GET | `/siltigna/flashcards?count=10` · `/siltigna/proverbs?count=5` | Random published entries |
| GET | `/siltigna/quiz?count=5` | `[{entry_id, siltigna_text, options[4]}]` |
| POST | `/siltigna/quiz/check` | `entry_id, choice` → `{correct, answer}` |
| POST | `/siltigna/suggestions` | `content:suggest`; `entry_id?, siltigna_text?, amharic_text?, english_text?, comment, agree_to_license=true` |
| GET | `/siltigna/review/sources` | `content:review`; licence and status counts |
| PATCH | `/siltigna/review/sources/{id}/license` | `content:license` 🔐 + recent password; `license_status, permission_reference` (required for `licensed`), `license_notes` |
| GET | `/siltigna/review/entries?status=&entry_type=&q=&source_id=` | `content:review` |
| POST | `/siltigna/review/entries/{id}` | `action: approve\|reject\|needs_changes\|edit, comment, edits{siltigna_text, amharic_text, english_text, part_of_speech, example_*, note, dialect}` |
| GET | `/siltigna/review/entries/{id}/history` | Versioned history |
| GET / POST | `/siltigna/review/suggestions` · `/{id}` | `action: accept\|reject` |

AI tutor messages may now include `feedback.sources`: `[{label, entry_id, siltigna, amharic, source_ref}]`.

## Admin — AI (🔐 2-step verification required)

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/admin/ai/providers` | `ai_providers:read`. Settings, key configured (yes/no only), effective models, today's requests, month's tokens, over-budget, usable |
| PATCH | `/admin/ai/providers/{key}` | `ai_providers:manage`. `enabled, priority, model_chat, model_practice, allow_minor_users (+ confirm_terms_allow_minors), daily_request_limit, monthly_token_budget, input_cost_per_mtok, output_cost_per_mtok, notes` |
| POST | `/admin/ai/providers/{key}/test` | `ai_providers:manage`. Optional `message, learning_language, explanation_language`. 20 per hour |
| GET | `/admin/ai/usage?days=7` | `ai_providers:read` |

## Admin

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/admin/users?q=&limit=&offset=` | `users:read` |
| POST | `/admin/users/{id}/roles` `{role}` | `roles:assign`; administrative roles also need `roles:assign_admin`; not yourself |
| DELETE | `/admin/users/{id}/roles/{role}` | same as above |
| PATCH | `/admin/users/{id}/active` `{is_active}` | `users:update`; staff accounts need `roles:assign_admin`; not yourself |
| GET | `/admin/audit-logs?action=&limit=&offset=` | `audit:read` |

## Health

`GET /health` → `{"status": "ok"}`

## Phase 5 — School and content

Student (signed in):
- `GET /api/v1/school/grades` · `GET /api/v1/school/grades/{n}/subjects` · `GET /api/v1/school/textbooks/{id}`
- `GET /api/v1/school/textbooks/{id}/file` — only if the licence allows downloads
- `GET /api/v1/school/chapters/{id}?offset&limit` — approved chapter, passages, approved lessons
- `POST /api/v1/school/chapters/{id}/ask` `{question, explain_language}` → `{answer, from_textbook[{text,source,label}], explanation, follow_up_question, covered_by_textbook}`

Content team:
- `GET /api/v1/content/curriculum`; `POST /content/subjects`, `POST /content/grades/{id}/subjects`, `DELETE /content/grade-subjects/{id}` (curriculum:manage)
- `GET/POST /api/v1/content/textbooks`; `POST /content/textbooks/{id}/versions` (multipart `file`) (content:create)
- `GET /content/versions/{id}`; `PATCH /content/chapters/{id}`; `POST /content/versions/{id}/chapters`; `POST /content/versions/{id}/reject` (content:review)
- `POST /content/versions/{id}/publish` (content:publish; needs licence + approved chapter)
- `GET/POST /content/chapters/{id}/lessons`; `PATCH /content/lessons/{id}`; `POST /content/lessons/{id}/submit`; `POST /content/lessons/{id}/review`
- `GET /content/sources/textbooks` (content:license)

Profile: `PATCH /api/v1/users/me` also accepts `ethiopic_font`, `arabic_font`, `text_size`.

## Phase 6 — Exams

Student (`exams:take`):
- `GET /api/v1/exams/assessments?grade=` — published exams with my best score and any open attempt
- `POST /api/v1/exams/assessments/{id}/attempts` — start or resume; returns questions without answers
- `POST /api/v1/exams/chapters/{id}/practice` · `GET /api/v1/exams/chapters/{id}/practice-available`
- `GET /api/v1/exams/attempts/{id}` · `PUT /api/v1/exams/attempts/{id}/answers/{question_id}` `{index|value|text}` · `POST /api/v1/exams/attempts/{id}/submit`
- `GET /api/v1/exams/attempts` · `GET /api/v1/exams/progress`

Parent: `GET /api/v1/family/children/{id}/exams` (active link required).

Content team:
- `GET/POST /api/v1/content/questions`, `PATCH /content/questions/{id}`, `POST .../submit` (content:create), `POST .../review` `{decision, comment}` and `POST .../retire` (content:review)
- `POST /api/v1/content/chapters/{id}/draft-questions` `{count, kinds, difficulty}` (content:create)
- `GET/POST /api/v1/content/assessments`, `PATCH /content/assessments/{id}`, `PUT /content/assessments/{id}/questions` `[{question_id, points}]` (content:create)
- `POST /content/assessments/{id}/publish` and `/archive` (content:publish)

## Phase 7 — Marketplace

Tutor (self): `GET/PUT /api/v1/tutors/me`, `POST /tutors/me/documents` (multipart `kind`, `file`), `PUT /tutors/me/availability`, `POST /tutors/me/submit`.
Browse (sign-in optional): `GET /api/v1/tutors?subject&language&grade&max_rate`, `GET /tutors/{id}`, `GET /tutors/{id}/open-times?duration&days`.
Bookings: `POST /api/v1/bookings`, `GET /bookings` (as student and as tutor), `POST /bookings/{id}/accept|decline|complete` (tutor:teach), `PATCH /bookings/{id}/meeting`, `POST /bookings/{id}/cancel` (student), `POST /bookings/{id}/review`.
Guardian: `GET /api/v1/family/children/{id}/bookings`, `POST /family/bookings/{id}/approve|decline`.
Verification (tutors:verify): `GET /api/v1/admin/tutors?status`, `GET /admin/tutors/documents/{id}/file`, `POST /admin/tutors/documents/{id}` `{status}`, `POST /admin/tutors/{id}/review` `{decision, comment, minors_cleared}`, `POST /admin/tutors/reviews/{id}/hide`.

## Phase 8 — Payments

- `GET /api/v1/payments/config` — is payment on, fee %, refund hours, minimum payout
- `POST /api/v1/payments/bookings/{id}/checkout` → `{id, checkout_url}` (adult student, or the linked parent of a child)
- `GET /api/v1/payments/{id}/status` — payer only; checks with Chapa while still open
- `GET /api/v1/payments/chapa/callback?trx_ref=` · `POST /api/v1/payments/chapa/webhook` (signed)
- Tutor: `GET /payments/earnings`, `PUT /payments/payout-account` (recent password), `POST /payments/payouts` `{amount_cents}`
- Finance: `GET /finance/summary`, `GET /finance/payments?status`, `POST /finance/payments/{id}/refunded` `{reference}`, `GET /finance/payouts?status`, `GET /finance/payouts/{id}/account`, `POST /finance/payouts/{id}/paid` `{reference}`, `POST /finance/payouts/{id}/reject` `{note}`
- Bookings now include `payment_status` and `can_pay`; `meeting_url` only after payment.

## Membership

- `GET /api/v1/membership/plans` (public) · `GET /api/v1/membership/me` (my plan, children's plans, today's usage)
- `POST /api/v1/membership/checkout` `{plan_key, for_user_id?}` → `{id, checkout_url}`; status via `GET /payments/{id}/status`
- Admin (`plans:manage`): `GET /api/v1/admin/membership/plans`, `PUT /admin/membership/plans/{key}`

## Phase 9 — Reports and moderation

- `GET /api/v1/reports/me?days=7|30` · `GET /api/v1/family/children/{id}/report?days=7|30`
- `POST /api/v1/moderation/reports` `{target_type: tutor|review|ai_message, target_id, reason, details}`
- `GET /api/v1/admin/moderation/reports?status=open|resolved|dismissed` · `POST /admin/moderation/reports/{id}/resolve` `{decision, note, hide_review}` (moderation:manage)
- `GET /api/v1/admin/overview?days=7|30|90` (reports:read; `money` only with finance:read)
- `PATCH /api/v1/me/profile` accepts `weekly_report_email`
- `GET /api/v1/siltigna/prompts` (content:suggest) → `{topics, items: [{key, topic, english, amharic, status: needed|waiting|done, answered_by_me}]}`
- `POST /api/v1/siltigna/suggestions` also accepts `prompt_key` (answer to a request: send only `siltigna_text`)
- `PUT /api/v1/siltigna/review/entries/{id}/audio` (content:review, multipart `file`, ≤ 2 MB) → entry; `DELETE` removes it; `GET /api/v1/siltigna/review/audio-status` → `{available}`
- `GET /api/v1/siltigna/entries/{id}/audio` → MP3 (approved entries; reviewers: any). `GET /api/v1/siltigna/entries/{id}/audio-link` → `{path}`, a 15-minute signed link `/siltigna/audio/{id}?exp=…&sig=…` that needs no sign-in (for the app's player). Entries have `has_audio`.
- `GET /api/v1/siltigna/topics` → `[{topic, count}]` (approved words and phrases); `GET /api/v1/siltigna/flashcards?topic=greetings`
- Classes: see `backend/app/api/classes.py` for the full list. Teachers: `POST /classes`, `GET /classes/teaching`, `GET /classes/{id}`, `PATCH /classes/{id}`, `POST /classes/{id}/new-code`, `DELETE /classes/{id}/students/{student_id}`, `GET /classes/{id}/homework-options`, `POST|DELETE /classes/{id}/homework`, `GET /classes/grade-subjects`. Students: `POST /classes/join {code}`, `GET /classes/me`, `POST /classes/{id}/leave`. Guardians: `GET /classes/guardian-requests`, `POST /classes/memberships/{id}/guardian {decision}`.
- `GET /api/v1/classes/{id}/report` (classes:teach, own class; 120/hour) → `{summary: {students, homework_set, completion_percent, average_percent, needs_help, active_this_week, sharing_week}, students: [{student_id, name, needs_help: [missing|low|inactive], homework_done, homework_missing, homework_late, homework_average_percent, shares_week, days_active_7, last_active, subject_practice_7, subject_average_7, results}], homework: [{id, title, due_at, done, missing, late, average_percent}]}`. Week numbers are null when the membership did not agree to share them.
- `PUT /api/v1/classes/memberships/{id}/sharing` `{share}` → `{shares_week}`: the adult student or a guardian turns week sharing on or off; a child can only turn it off (403 "Ask your parent or guardian to turn this on.")
- `GET /api/v1/classes/guardian-classes` (family:manage) → the guardian's children's active classes `[{membership_id, child, class_name, teacher, grade_subject, shares_week}]`
- `GET /api/v1/classes/me` class cards also carry `membership_id, shares_week, can_share, can_stop`
- `GET /api/v1/classes/{id}/report.csv` → the same as a spreadsheet (UTF-8; cells starting with = + - @ are made harmless)
- `GET /api/v1/admin/system` (system:read; 30/hour) → `{stage, checked_at, database_version, code_version, summary: {FAIL, WARN, PASS}, checks: [{level, name, text, params}], jobs: [{name, state, last_run, last_success, sent, error}]}`. Problems first; texts are templates the website translates.
- `GET /api/v1/push/status` (signed in) → `{available, phones}`: available is false until Firebase is set up
- `POST /api/v1/push/devices` `{token, platform: android|ios, lang: en|am|ar}` → `{ok}`; 503 when not available; 30/hour
- `POST /api/v1/push/devices/remove` `{token}` → `{ok}` (only your own phones)
- `GET /api/v1/family/weekly` (family:manage) → `{children: [{id, name, period_start, period_end, this_week, last_week, activity[7], streak, active_today, strongest, needs_practice, homework[], waiting: {class_requests, lesson_approvals}}]}`
- `GET /api/v1/notices?limit=1..50` → `{items: [{id, kind: lesson|payment|account|reminder, key, title, body, params, note, link, created_at, read}], unread}`. `title` and `body` are English templates: translate, then fill `{params}` (`when` is an ISO time — show it in local time). `note` is someone's own words: show as written.
- `POST /api/v1/notices/read` `{ids?: [...]}` → `{unread}` (all when `ids` is left out)
- `PATCH /api/v1/me/profile` also accepts `study_reminder`, `study_reminder_hour` (0–23, learner's time zone), `study_reminder_email`
- `POST /api/v1/activity/offline-days` `{days: [YYYY-MM-DD, …]}` (1–31 days) → `{recorded, ignored}`. Days the app was used offline for learning; only today and the 14 days before (learner's time zone) count, once each, for the streak only. 20 calls an hour.

## Your data

- `GET /api/v1/me/export` — JSON download of the signed-in person's data (5 per day)
- `GET /api/v1/me/deletion-check` → `{can_delete, problems[]}`
- `POST /api/v1/me/delete` `{password, confirm: "DELETE"}` — anonymises the account and signs out everywhere
- `POST /api/v1/family/children/{id}/delete` `{password, confirm: "DELETE"}` — guardian deletes a linked child's account
