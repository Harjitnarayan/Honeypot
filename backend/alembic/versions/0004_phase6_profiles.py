"""Phase 6 suspect_profiles table.

Revision ID: 0004_phase6_profiles
Revises: 0003_phase4_extraction_correlation
Create Date: 2026-12-26
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_phase6_profiles"
down_revision: Union[str, None] = "0003_phase4_extraction_correlation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "suspect_profiles",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("case_id", sa.Uuid(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("profile_label", sa.String(length=255), nullable=False),
        sa.Column("fraud_category", sa.String(length=100), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("evidence_refs", sa.JSON(), nullable=False),
        sa.Column("contradictions", sa.JSON(), nullable=False),
        sa.Column("open_questions", sa.JSON(), nullable=False),
        sa.Column("approved_conversation_ids", sa.JSON(), nullable=False),
        sa.Column("generation_mode", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_suspect_profiles_case_id", "suspect_profiles", ["case_id"])


def downgrade() -> None:
    op.drop_table("suspect_profiles")
