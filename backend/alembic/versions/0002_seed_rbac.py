"""Seed roles and permissions from app/rbac/permissions.py.

Re-run `python -m app.cli sync-rbac` after changing the permission matrix.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
from sqlalchemy.orm import Session

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    from app.rbac.permissions import sync_rbac

    sync_rbac(Session(bind=op.get_bind()))


def downgrade() -> None:
    op.execute("DELETE FROM role_permissions")
    op.execute("DELETE FROM permissions")
    op.execute("DELETE FROM roles WHERE id NOT IN (SELECT role_id FROM user_roles)")
