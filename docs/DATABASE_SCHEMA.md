# Database Schema

Managed by Alembic (`backend/alembic/versions`). All timestamps are UTC. Primary keys are UUID strings.

| Migration | Contents |
| --- | --- |
| `0001` | Tables below |
| `0002` | Seeds roles, permissions and role_permissions from `app/rbac/permissions.py` |
| `0005` | `content_sources`, `siltigna_entries`, `siltigna_review_records`, `siltigna_suggestions`; re-syncs RBAC |
| `0004` | `ai_providers` (seeded), `ai_practice_items`, `ai_usage_records.cost_estimate_usd` |
| `0003` | Family tables; `users.username`, nullable `users.email`, 2-step columns; `user_sessions.mfa_pending` and `reauth_at`; re-syncs RBAC |

## Tables

| Table | Key columns | Notes |
| --- | --- | --- |
| `users` | `email` (unique, nullable), `username` (unique, nullable), `password_hash`, `is_active`, `email_verified_at`, `last_login_at`, `mfa_secret_encrypted`, `mfa_enabled_at`, `mfa_recovery_hashes` | Email can be empty only for parent-created child accounts |
| `student_profiles` | `user_id` (unique), `date_of_birth`, `grade_level` | Used for age rules |
| `parent_child_links` | `parent_user_id`, `child_user_id`, `status` (pending/active/revoked), `consent_method`, `invite_email`, `invite_token_hash`, `invite_expires_at`, `consented_at`, `revoked_at` | Unique per (parent, child) |
| `parent_controls` | `child_user_id` (unique), `ai_chat_enabled`, `daily_ai_messages`, `allowed_start`, `allowed_end`, `require_tutor_approval`, `require_booking_approval`, `updated_by` | |
| `profiles` | `user_id` (unique FK), `full_name`, `preferred_language`, `learning_language`, `proficiency_level`, `country`, `time_zone` | 1:1 with users |
| `user_sessions` | `user_id`, `token_hash` (unique), `csrf_token`, `expires_at`, `revoked_at`, `mfa_pending`, `reauth_at`, `ip_address`, `user_agent` | Only the SHA-256 of the session token is stored |
| `auth_tokens` | `user_id`, `purpose` (`verify_email` / `reset_password`), `token_hash`, `expires_at`, `used_at` | Single-use; issuing a new one voids older ones |
| `roles` | `key` (unique), `name`, `description` | 12 roles |
| `permissions` | `key` (unique), `description` | |
| `role_permissions` | (`role_id`, `permission_id`) PK | |
| `user_roles` | `user_id`, `role_id` (unique pair), `granted_by`, `granted_at` | A user may hold several roles |
| `audit_logs` | `actor_user_id`, `action`, `target_type`, `target_id`, `ip_address`, `details` (JSON), `created_at` | Append-only; never contains passwords, tokens or message text |
| `ai_conversations` | `user_id`, `title`, `learning_language`, `explanation_language`, `level` | Indexed by (`user_id`, `updated_at`) |
| `ai_messages` | `conversation_id`, `role`, `content`, `feedback` (JSON), `provider`, `model` | |
| `content_sources` | `key`, `title`, `author`, `year`, `kind`, `license_status`, `permission_reference`, `license_notes`, `license_recorded_by/at`, `file_sha256` | Licence gate |
| `siltigna_entries` | `source_id`, `import_key` (unique per source), `source_ref`, `entry_type`, `siltigna_text`, `amharic_text`, `english_text`, `part_of_speech`, `sense`, `parent_headword`, `example_*`, `note`, `see_also`, `dialect`, `review_status`, `reviewed_by/at`, `version`, `search_text` | See SILTIGNA_DATA_INTEGRATION.md |
| `siltigna_review_records` | `entry_id`, `reviewer_id`, `action`, `from_status`, `to_status`, `version`, `changes` (JSON old/new), `comment` | History and versioning |
| `siltigna_suggestions` | `entry_id?`, `submitted_by`, proposed texts, `comment`, `status`, `handled_by/at` | |
| `ai_providers` | `key` (unique), `enabled`, `priority`, `model_chat`, `model_practice`, `allow_minor_users`, `daily_request_limit`, `monthly_token_budget`, `input_cost_per_mtok`, `output_cost_per_mtok`, `notes`, `updated_by` | No API keys |
| `ai_practice_items` | `user_id`, `kind` (vocabulary/grammar), `language`, `level`, `payload` (JSON), `answer` (server-only), `student_answer`, `is_correct`, `provider`, `model`, `answered_at` | |
| `ai_usage_records` | `user_id`, `provider`, `model`, `workload`, `status`, `error_code`, token counts, `latency_ms` | One row per provider attempt, used for cost and abuse monitoring |

Deleting a user cascades to their profile, sessions, tokens, roles and conversations. Audit and usage rows keep the record with `user_id` set to NULL.

Tables for the later modules (parent links, curricula, questions, bookings, payments and so on) will be added in their phases. They are listed in master prompt §23.

## Migration 0006 — school

`curricula`, `grades`, `subjects`, `grade_subjects`, `stored_files`, `textbooks`, `textbook_versions`, `chapters`, `lessons`, `document_chunks`;
profile columns `ethiopic_font`, `arabic_font`, `text_size`. Seeds the Ethiopian general-education curriculum, Grades 1–12 and 13 subjects (no grade–subject links). See CURRICULUM_MANAGEMENT.md.

## Migration 0007 — exams

`questions` (kind, stem, options, answer JSON, explanation, origin teacher|ai_draft, source_page, review_status), `assessments`, `assessment_questions` (position, points),
`attempts` (mode assessment|chapter_practice, ordered item snapshot, due_at, status, score), `attempt_answers` (response, is_correct, points_awarded). Adds permission `exams:take`.

## Migration 0008 — marketplace

`tutor_profiles`, `tutor_documents` (→ `files`), `availability_slots`, `bookings` (UTC start/end, status, price snapshot, guardian decision, meeting link), `tutor_reviews` (one per booking). Adds permissions `tutor:apply`, `tutor:teach`, `tutors:verify`, `bookings:create`.

## Migration 0009 — payments

`payments` (tx_ref unique, amount/fee/tutor share in santim, status, provider reference, refund fields), `payout_accounts` (encrypted number, last 4), `payouts` (snapshot of account, reference, processed_by); `bookings.payment_status`.

## Migration 0010 — membership

`plans` (seeded Free/Standard/Premium/Platinum), `subscriptions` (beneficiary, payer, plan snapshot, start/end), `payments.purpose` and `payments.subscription_id` (`booking_id` now nullable). Adds permission `plans:manage`.

## Migration 0011 — moderation

`reports` (reporter, target, reason, details, status, resolution). `profiles.weekly_report_email`. Permissions `reports:read`, `moderation:manage`.

## offline_study_days (migration 0018)

One row per learner per day studied offline in the app (`user_id`, `day` in the learner's time zone, `recorded_at`). Unique per (user_id, day); deleted with the user. Counts for the streak only.

## notices (migration 0019)

One row per notice: `user_id`, `kind`, `key` (template in app/services/notices.py), `params` (JSON), `note` (someone's own words), `link` (a screen), `created_at`, `read_at`. Deleted with the user. Profiles gain `study_reminder`, `study_reminder_hour` (default 18) and `study_reminder_email`.

## Siltigna topics and phrase requests (migration 0020)

`siltigna_entries.topic`; `siltigna_suggestions.prompt_key` and `topic`. An entry made from a request has `source_ref = "prompt:<key>"` in the community source.

## classrooms, class_members, homework (migration 0022)

`classrooms` (teacher, name, optional grade_subject, unique join_code, status). `class_members` (class, student, status active | pending_guardian | declined | removed | left, decided_by). `homework` (class, kind assessment | chapter_practice, target, due_at, instructions). Results are read from `attempts` started after the homework was set.
