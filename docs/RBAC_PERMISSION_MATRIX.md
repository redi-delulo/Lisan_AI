# RBAC Permission Matrix

Generated from `backend/app/rbac/permissions.py` (the single source of truth). After changing that file, update this table and sync the database:

```bash
cd backend && python -m app.cli sync-rbac   # updates the database tables
```

Rules: deny by default · checked on the backend only · roles sent by clients are ignored · resource-level checks (own records, linked children, assigned students) are applied on top of these permissions.

## Roles

| Key | Name | Administrative | Self-service at sign-up |
|---|---|---|---|
| `student` | Student | no | yes |
| `child_student` | Child Student | no | no |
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

Administrative roles can only be granted or removed by a user holding `roles:assign_admin` (Super Administrator). Nobody can change their own roles.

## Permissions by role

| Permission | student | child_student | parent | teacher | school_teacher | content_contributor | curriculum_reviewer | support_agent | finance_admin | school_admin | platform_admin | super_admin |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `profile:read_own` — Read own profile | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `profile:update_own` — Update own profile | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `ai:chat` — Use the AI tutor | ✅ | ✅ | ✅ | ✅ | ✅ |  |  |  |  |  |  | ✅ |
| `users:read` — List and view user accounts |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `users:update` — Activate/deactivate user accounts |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `roles:assign` — Grant or revoke non-administrative roles |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `roles:assign_admin` — Grant or revoke administrative roles |  |  |  |  |  |  |  |  |  |  |  | ✅ |
| `audit:read` — Read audit logs |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `ai_providers:read` — View AI provider configuration and usage |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `ai_providers:manage` — Change AI provider configuration |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `content:create` — Create educational content |  |  |  |  |  | ✅ |  |  |  |  | ✅ | ✅ |
| `content:review` — Review and approve educational content |  |  |  |  |  |  | ✅ |  |  |  | ✅ | ✅ |
| `content:publish` — Publish approved educational content |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ |
| `finance:read` — View financial records |  |  |  |  |  |  |  |  | ✅ |  |  | ✅ |
| `finance:manage` — Process refunds and payouts |  |  |  |  |  |  |  |  | ✅ |  |  | ✅ |
| `support:read_accounts` — View limited account details for support |  |  |  |  |  |  |  | ✅ |  |  |  | ✅ |

## Resource-level rules in force (Phase 1)

- `/api/v1/me/*` only ever reads or writes the signed-in user's own record.
- AI conversations: a user can list, read and post only to conversations they own; other users' conversation IDs return 404.
- Admin endpoints refuse to change the caller's own roles or active status.
- Disabling an account revokes all of its sessions immediately.

Parent→child, teacher→assigned-student and reviewer→assigned-content rules arrive with those features (Phases 2, 5, 7).
