"""Central RBAC definition — the single source of truth for roles and permissions.

Rules (master prompt §5):
- Deny by default: a user can do something only if one of their roles grants
  the permission explicitly.
- The backend decides; roles sent by a client are never trusted.
- Resource-level rules (own records, linked children, assigned students) are
  enforced in addition to these coarse permissions, in the service layer.

`sync_rbac()` writes this matrix into the `roles`, `permissions` and
`role_permissions` tables so it can be inspected and audited in the database.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.rbac import Permission, Role, RolePermission

# ---------------------------------------------------------------------------
# Permissions
# ---------------------------------------------------------------------------
PERMISSIONS: dict[str, str] = {
    # Own account
    "profile:read_own": "Read own profile",
    "profile:update_own": "Update own profile",
    # AI tutor
    "ai:chat": "Use the AI tutor",
    "tutor:apply": "Apply to teach on the marketplace (adults only, checked by the service)",
    "tutor:teach": "Manage own tutor availability and answer booking requests (verified tutors)",
    "tutors:verify": "Check tutor documents and approve, reject or suspend tutors",
    "bookings:create": "Request lessons with verified tutors",
    "exams:take": "Take published quizzes, mock exams and chapter practice; see own results",
    # Family (resource-level: only children with an ACTIVE link to this guardian)
    "family:manage": "Create and link child accounts, set parental controls, view linked children's learning activity",
    # Users & roles (administration)
    "users:read": "List and view user accounts",
    "users:update": "Activate/deactivate user accounts",
    "roles:assign": "Grant or revoke non-administrative roles",
    "roles:assign_admin": "Grant or revoke administrative roles",
    "audit:read": "Read audit logs",
    "system:read": "See system status: settings checks and background jobs (no secrets)",
    "reports:read": "See platform statistics (overview dashboard)",
    "moderation:manage": "Review user reports and hide unsafe content",
    # AI administration
    "ai_providers:read": "View AI provider configuration and usage",
    "ai_providers:manage": "Change AI provider configuration",
    # Content (used from Phase 4/5 onward)
    "content:create": "Create educational content",
    "content:review": "Review and approve educational content",
    "content:publish": "Publish approved educational content",
    "content:license": "Record licences and permissions for content sources",
    "content:suggest": "Suggest corrections or new entries (native speakers)",
    "curriculum:manage": "Manage curricula, grades, subjects and which subjects each grade has",
    # Finance (Phase 8)
    "finance:read": "View financial records",
    "finance:manage": "Process refunds and payouts",
    "plans:manage": "Change membership plan prices, limits and descriptions",
    # Competitions
    "competitions:manage": "Create, publish and cancel competitions, and publish their results",
    # Classrooms
    "classes:teach": "Create classes, set homework and see results of students in own classes",
    # Support
    "support:read_accounts": "View limited account details for support",
}

# ---------------------------------------------------------------------------
# Roles (master prompt §5). Keys are stable identifiers stored in the DB.
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class RoleDef:
    name: str
    description: str
    permissions: frozenset[str]
    administrative: bool = False


_BASE_ACCOUNT = frozenset({"profile:read_own", "profile:update_own"})
_BASE_LEARNER = _BASE_ACCOUNT | {"ai:chat", "content:suggest", "exams:take", "bookings:create", "tutor:apply"}

ROLES: dict[str, RoleDef] = {
    "student": RoleDef("Student", "Learner account", _BASE_LEARNER),
    "child_student": RoleDef("Child Student", "Learner under 18, restricted by guardian controls", _BASE_ACCOUNT | {"ai:chat", "exams:take", "bookings:create"}),
    "parent": RoleDef("Parent / Guardian", "Manages linked child accounts", _BASE_ACCOUNT | {"ai:chat", "family:manage", "content:suggest", "bookings:create", "tutor:apply"}),
    "teacher": RoleDef("Teacher / Freelancer", "Verified marketplace tutor (granted when a verifier approves the profile)", _BASE_LEARNER | {"tutor:teach", "classes:teach"}),
    "school_teacher": RoleDef("School Teacher", "Teacher at a school organization", _BASE_LEARNER | {"content:create", "classes:teach"}),
    "content_contributor": RoleDef("Content Contributor", "Creates draft content", _BASE_ACCOUNT | {"content:create", "content:suggest"}),
    "curriculum_reviewer": RoleDef(
        "Curriculum Reviewer", "Reviews assigned content; no financial or private student data",
        _BASE_ACCOUNT | {"content:review", "content:suggest"},
    ),
    "support_agent": RoleDef(
        "Support Agent", "Helps users with account problems", _BASE_ACCOUNT | {"support:read_accounts", "moderation:manage"}, True,
    ),
    "finance_admin": RoleDef(
        "Finance Administrator", "Financial records only; no student conversations",
        _BASE_ACCOUNT | {"finance:read", "finance:manage"}, True,
    ),
    "school_admin": RoleDef("School Administrator", "Manages a school organization", _BASE_ACCOUNT | {"content:create"}, True),
    "platform_admin": RoleDef(
        "Platform Administrator", "Operates the platform",
        _BASE_ACCOUNT | {
            "users:read", "users:update", "roles:assign", "audit:read", "system:read",
            "ai_providers:read", "ai_providers:manage",
            "content:create", "content:review", "content:publish", "content:license", "curriculum:manage", "tutors:verify", "plans:manage", "reports:read", "moderation:manage", "competitions:manage",
        },
        True,
    ),
    "super_admin": RoleDef("Super Administrator", "Full control", frozenset(PERMISSIONS), True),
}

# Roles a person may pick for themselves at sign-up. Everything else is granted by staff.
SELF_SERVICE_ROLES: frozenset[str] = frozenset({"student", "parent"})

# Permissions that need 2-step verification when REQUIRE_STAFF_MFA is on (master prompt §5.10).
STAFF_PERMISSIONS: frozenset[str] = frozenset({
    "users:read", "users:update", "roles:assign", "roles:assign_admin", "audit:read", "system:read",
    "ai_providers:read", "ai_providers:manage", "content:publish", "content:license", "curriculum:manage", "tutors:verify", "plans:manage", "reports:read", "moderation:manage",
    "competitions:manage", "finance:read", "finance:manage", "support:read_accounts",
})

for _key, _role in ROLES.items():
    _unknown = _role.permissions - PERMISSIONS.keys()
    assert not _unknown, f"Role {_key} references unknown permissions {_unknown}"


def permissions_for_roles(role_keys: set[str]) -> set[str]:
    granted: set[str] = set()
    for key in role_keys:
        role = ROLES.get(key)
        if role:
            granted |= role.permissions
    return granted


def sync_rbac(db: Session) -> None:
    """Make the database tables match the matrix above (idempotent)."""
    perms = {p.key: p for p in db.scalars(select(Permission))}
    for key, description in PERMISSIONS.items():
        if key not in perms:
            perms[key] = Permission(key=key, description=description)
            db.add(perms[key])
        else:
            perms[key].description = description

    roles = {r.key: r for r in db.scalars(select(Role))}
    for key, definition in ROLES.items():
        if key not in roles:
            roles[key] = Role(key=key, name=definition.name, description=definition.description)
            db.add(roles[key])
        else:
            roles[key].name = definition.name
            roles[key].description = definition.description
    db.flush()

    for key, definition in ROLES.items():
        role = roles[key]
        db.execute(delete(RolePermission).where(RolePermission.role_id == role.id))
        for perm_key in sorted(definition.permissions):
            db.add(RolePermission(role_id=role.id, permission_id=perms[perm_key].id))
    db.commit()
