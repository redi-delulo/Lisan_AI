"""Operational commands.

    python -m app.cli sync-rbac
    python -m app.cli create-superadmin --email you@example.com --name "Your Name"

The super-admin password is read interactively (never from argv, which is
visible in shell history and process lists) or from LISAN_ADMIN_PASSWORD.
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys

from sqlalchemy import select

from app.core.db import SessionLocal
from app.core.security import hash_password, validate_password_strength
from app.models.base import utcnow
from app.models.rbac import Role, UserRole
from app.models.user import Profile, User
from app.rbac.permissions import sync_rbac
from app.services import audit


def create_superadmin(email: str, name: str) -> int:
    password = os.environ.get("LISAN_ADMIN_PASSWORD") or getpass.getpass("Password: ")
    problem = validate_password_strength(password)
    if problem:
        print(problem, file=sys.stderr)
        return 1
    with SessionLocal() as db:
        sync_rbac(db)
        email = email.lower().strip()
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(email=email, password_hash=hash_password(password), email_verified_at=utcnow())
            user.profile = Profile(full_name=name)
            db.add(user)
            db.flush()
        role = db.scalar(select(Role).where(Role.key == "super_admin"))
        assert role is not None
        if not db.scalar(select(UserRole.id).where(UserRole.user_id == user.id, UserRole.role_id == role.id)):
            db.add(UserRole(user_id=user.id, role_id=role.id))
        audit.record(db, "rbac.superadmin_bootstrap", target_type="user", target_id=user.id, details={"via": "cli"})
        db.commit()
    print(f"Super administrator ready: {email}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sync-rbac")
    p = sub.add_parser("create-superadmin")
    p.add_argument("--email", required=True)
    p.add_argument("--name", required=True)
    args = parser.parse_args()
    if args.cmd == "sync-rbac":
        with SessionLocal() as db:
            sync_rbac(db)
        print("RBAC roles and permissions synced.")
        return 0
    return create_superadmin(args.email, args.name)


if __name__ == "__main__":
    raise SystemExit(main())
