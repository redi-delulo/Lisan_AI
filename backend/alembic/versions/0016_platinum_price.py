"""Platinum plan price: 300 Birr (confirmed by the owner), not 3,000.

Only changes the row if it still has the old seeded price, so a price an administrator set by hand is kept.

Revision ID: 0016
Revises: 0015
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: Union[str, Sequence[str], None] = "0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(sa.text("UPDATE plans SET price_birr = 300 WHERE key = 'platinum' AND price_birr = 3000"))


def downgrade() -> None:
    op.execute(sa.text("UPDATE plans SET price_birr = 3000 WHERE key = 'platinum' AND price_birr = 300"))
