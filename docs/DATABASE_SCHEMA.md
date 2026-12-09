# Database Schema

Managed by Alembic (`backend/alembic/versions`). All timestamps are UTC. Primary keys are UUID strings.

| Migration | Contents |
| --- | --- |
| `0001` | Tables below |
| `0002` | Seeds roles, permissions and role_permissions from `app/rbac/permissions.py` |

## Tables

| Table | Key columns | Notes |
| --- | --- | --- |
| `users` | `email` (unique), `password_hash`, `is_active`, `email_verified_at`, `last_login_at` | Argon2id hash; email stored lower-case |
| `profiles` | `user_id` (unique FK), `full_name`, `preferred_language`, `learning_language`, `proficiency_level`, `country`, `time_zone` | 1:1 with users |
| `user_sessions` | `user_id`, `token_hash` (unique), `csrf_token`, `expires_at`, `revoked_at`, `ip_address`, `user_agent` | Only the SHA-256 of the session token is stored |
| `auth_tokens` | `user_id`, `purpose` (`verify_email` / `reset_password`), `token_hash`, `expires_at`, `used_at` | Single-use; issuing a new one voids older ones |
| `roles` | `key` (unique), `name`, `description` | 12 roles |
| `permissions` | `key` (unique), `description` | |
| `role_permissions` | (`role_id`, `permission_id`) PK | |
| `user_roles` | `user_id`, `role_id` (unique pair), `granted_by`, `granted_at` | A user may hold several roles |
| `audit_logs` | `actor_user_id`, `action`, `target_type`, `target_id`, `ip_address`, `details` (JSON), `created_at` | Append-only; never contains passwords, tokens or message text |
| `ai_conversations` | `user_id`, `title`, `learning_language`, `explanation_language`, `level` | Indexed by (`user_id`, `updated_at`) |
| `ai_messages` | `conversation_id`, `role`, `content`, `feedback` (JSON), `provider`, `model` | |
| `ai_usage_records` | `user_id`, `provider`, `model`, `workload`, `status`, `error_code`, token counts, `latency_ms` | One row per provider attempt, used for cost and abuse monitoring |

Deleting a user cascades to their profile, sessions, tokens, roles and conversations. Audit and usage rows keep the record with `user_id` set to NULL.

Tables for the later modules (parent links, curricula, questions, bookings, payments and so on) will be added in their phases. They are listed in master prompt §23.
