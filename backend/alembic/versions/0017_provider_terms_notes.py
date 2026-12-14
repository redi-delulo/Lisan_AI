"""Provider notes: what each provider's terms say about apps used by people under 18 (checked 2026-12-14).

A summary for administrators, not legal advice. Only fills notes that are still empty, so an admin's own notes are kept.

Revision ID: 0017
Revises: 0016
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: Union[str, Sequence[str], None] = "0016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NOTES = {
    "groq": "Groq Services Agreement (Oct 2025): allowed in apps likely used by under-18s, but you are solely responsible for following the "
            "laws on minors and their data. Groq may not train on your inputs or outputs. Check the current terms before enabling for children.",
    "openai": "OpenAI under-18 guidance: allowed with extra safeguards; for children under 13 (or the local age of digital consent) zero data "
              "retention must be in place first. Check the current terms before enabling for children.",
}


def upgrade() -> None:
    for key, note in NOTES.items():
        op.execute(sa.text("UPDATE ai_providers SET notes = :n WHERE key = :k AND (notes IS NULL OR notes = '')").bindparams(n=note, k=key))


def downgrade() -> None:
    for key, note in NOTES.items():
        op.execute(sa.text("UPDATE ai_providers SET notes = '' WHERE key = :k AND notes = :n").bindparams(n=note, k=key))
