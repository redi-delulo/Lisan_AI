"""New permission system:read (Admin → System) for platform admins and super admins.

Revision ID: 0027
Revises: 0026
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0027"
down_revision: Union[str, Sequence[str], None] = "0026"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    from sqlalchemy.orm import Session

    from app.rbac.permissions import sync_rbac

    sync_rbac(Session(bind=op.get_bind()))


def downgrade() -> None:
    # The permission row stays; it grants nothing without the code that checks it.
    pass
