from __future__ import annotations

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.audit import AuditLog
from app.models.rbac import Role, UserRole
from app.models.base import utcnow
from app.models.user import User
from app.rbac.permissions import PERMISSIONS, ROLES, permissions_for_roles
from tests.conftest import csrf, make_client, signup


def grant(email: str, role_key: str, mfa: bool = True) -> None:
    """Give a role directly in the database. Staff get 2-step verification marked as on."""
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        role = db.scalar(select(Role).where(Role.key == role_key))
        db.add(UserRole(user_id=user.id, role_id=role.id))
        if mfa:
            user.mfa_enabled_at = utcnow()
        db.commit()


def test_permission_matrix_is_deny_by_default():
    assert permissions_for_roles(set()) == set()
    assert permissions_for_roles({"not-a-role"}) == set()
    assert "users:read" not in permissions_for_roles({"student", "parent", "teacher"})
    assert permissions_for_roles({"super_admin"}) == set(PERMISSIONS)
    # Reviewers and finance staff are separated (§21).
    assert not permissions_for_roles({"curriculum_reviewer"}) & {"finance:read", "users:read"}
    assert "ai:chat" not in permissions_for_roles({"finance_admin"})


def test_all_prompt_roles_exist():
    assert {
        "student", "child_student", "parent", "teacher", "school_teacher", "content_contributor",
        "curriculum_reviewer", "support_agent", "finance_admin", "school_admin", "platform_admin", "super_admin",
    } <= set(ROLES)


def test_student_cannot_use_admin_endpoints(client):
    signup(client)
    assert client.get("/api/v1/admin/users").status_code == 403
    assert client.get("/api/v1/admin/audit-logs").status_code == 403
    me = client.get("/api/v1/auth/me").json()["user"]["id"]
    r = client.post(f"/api/v1/admin/users/{me}/roles", json={"role": "super_admin"}, headers=csrf(client))
    assert r.status_code == 403


def test_platform_admin_can_manage_normal_roles_but_not_admin_roles(client):
    signup(client, "admin@example.com", name="Admin One")
    grant("admin@example.com", "platform_admin")
    other = make_client()
    signup(other, "student@example.com")
    student_id = other.get("/api/v1/auth/me").json()["user"]["id"]

    r = client.get("/api/v1/admin/users?q=student")
    assert r.status_code == 200 and r.json()["total"] == 1

    r = client.post(f"/api/v1/admin/users/{student_id}/roles", json={"role": "content_contributor"}, headers=csrf(client))
    assert r.status_code == 200 and "content_contributor" in r.json()["roles"]

    r = client.post(f"/api/v1/admin/users/{student_id}/roles", json={"role": "super_admin"}, headers=csrf(client))
    assert r.status_code == 403

    r = client.post(f"/api/v1/admin/users/{student_id}/roles", json={"role": "made-up"}, headers=csrf(client))
    assert r.status_code == 400

    with SessionLocal() as db:
        actions = set(db.scalars(select(AuditLog.action)))
    assert "rbac.role_granted" in actions


def test_admin_cannot_change_own_roles(client):
    signup(client, "boss@example.com")
    grant("boss@example.com", "super_admin")
    me = client.get("/api/v1/auth/me").json()["user"]["id"]
    r = client.post(f"/api/v1/admin/users/{me}/roles", json={"role": "finance_admin"}, headers=csrf(client))
    assert r.status_code == 403


def test_deactivating_user_revokes_their_sessions(client):
    signup(client, "boss@example.com")
    grant("boss@example.com", "super_admin")
    victim = make_client()
    signup(victim, "s2@example.com")
    victim_id = victim.get("/api/v1/auth/me").json()["user"]["id"]
    r = client.patch(f"/api/v1/admin/users/{victim_id}/active", json={"is_active": False}, headers=csrf(client))
    assert r.status_code == 200
    assert victim.get("/api/v1/auth/me").status_code == 401


def test_audit_log_never_stores_passwords(client):
    signup(client)
    with SessionLocal() as db:
        for row in db.scalars(select(AuditLog)):
            assert "password" not in str(row.details).lower()


def test_staff_without_2_step_verification_cannot_use_admin_tools(client):
    signup(client, "admin@example.com")
    grant("admin@example.com", "platform_admin", mfa=False)
    r = client.get("/api/v1/admin/users")
    assert r.status_code == 403 and "2-step" in r.json()["detail"]
