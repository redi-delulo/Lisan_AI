# RBAC Permission Matrix

Generated from `backend/app/rbac/permissions.py`, the single source of truth. After changing that file, update this table and run `python -m app.cli sync-rbac` (new migrations also re-sync).

Rules:
- Deny by default.
- Checked on the backend only; roles sent by clients are ignored.
- Resource-level checks are applied on top of these permissions (own records, linked children, assigned students).
- Permissions marked 🔐 also need **2-step verification** (`REQUIRE_STAFF_MFA`).

## Roles

| Key | Name | Administrative | Self-service at sign-up |
|---|---|---|---|
| `student` | Student | no | yes |
| `child_student` | Child Student | no | automatic for 13–17 students |
| `parent` | Parent / Guardian | no | yes |
| `teacher` | Teacher / Freelancer | no | no |
| `school_teacher` | School Teacher | no | no |
| `content_contributor` | Content Contributor | no | no |
| `curriculum_reviewer` | Curriculum Reviewer | no | no |
| `support_agent` | Support Agent | yes | no |
| `finance_admin` | Finance Administrator | yes | no |
| `school_admin` | School Administrator | yes | no |
| `platform_admin` | Platform Administrator | yes | no |
| `super_admin` | Super Administrator | yes | no |

Only a Super Administrator (`roles:assign_admin`) can grant or remove administrative roles. Nobody can change their own roles.

## Permissions by role

| Permission | student | child_student | parent | teacher | school_teacher | content_contributor | curriculum_reviewer | support_agent | finance_admin | school_admin | platform_admin | super_admin |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `profile:read_own` — Read own profile | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `profile:update_own` — Update own profile | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `ai:chat` — Use the AI tutor | ✅ | ✅ | ✅ | ✅ | ✅ |  |  |  |  |  |  | ✅ |
| `family:manage` — Create and link child accounts, set parental controls, view linked children's learning activity |  |  | ✅ |  |  |  |  |  |  |  |  | ✅ |
| `users:read` 🔐 — List and view user accounts |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `users:update` 🔐 — Activate/deactivate user accounts |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `roles:assign` 🔐 — Grant or revoke non-administrative roles |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `roles:assign_admin` 🔐 — Grant or revoke administrative roles |  |  |  |  |  |  |  |  |  |  |  | ✅ |
| `audit:read` 🔐 — Read audit logs |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `system:read` 🔐 — See system status: settings checks and background jobs (no secrets) |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `ai_providers:read` 🔐 — View AI provider configuration and usage |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `ai_providers:manage` 🔐 — Change AI provider configuration |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `content:create` — Create educational content |  |  |  |  |  | ✅ |  |  |  |  | ✅ | ✅ |
| `content:review` — Review and approve educational content |  |  |  |  |  |  | ✅ |  |  |  | ✅ | ✅ |
| `content:publish` 🔐 — Publish approved educational content |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `finance:read` 🔐 — View financial records |  |  |  |  |  |  |  |  | ✅ |  |  | ✅ |
| `finance:manage` 🔐 — Process refunds and payouts |  |  |  |  |  |  |  |  | ✅ |  |  | ✅ |
| `support:read_accounts` 🔐 — View limited account details for support |  |  |  |  |  |  |  | ✅ |  |  |  | ✅ |

## Resource-level rules in force

- `/api/v1/me/*` only reads or writes the signed-in user's own record.
- AI conversations can be listed, read and written only by their owner. Other users' IDs return 404.
- `family:manage` reaches a child only through an **active** `parent_child_links` row for that parent. Anyone else gets 404.
- Students under 18 can use the AI tutor only after a guardian link is active. The guardian's controls (on/off, daily limit, hours) are checked on every request.
- Changing parental controls, resetting a child's password and unlinking a child need the password confirmed in the last 10 minutes.
- Admin endpoints refuse to change the caller's own roles or active status. Disabling an account revokes its sessions.

Teacher → assigned student and reviewer → assigned content rules arrive with those features (Phases 5 and 7).


## Phase 6

`exams:take` — student, child_student, teacher, school_teacher (all learner roles). Question and exam authoring reuse `content:create`, review uses `content:review`, publishing exams uses `content:publish`.

## Phase 7

- `tutor:apply` — student, parent, teacher, school_teacher (service also checks 18+ and verified email).
- `tutor:teach` — teacher (granted automatically when a verifier approves the profile).
- `bookings:create` — student, child_student, parent, teacher, school_teacher.
- `tutors:verify` — platform_admin, super_admin (staff permission: needs 2-step verification).
