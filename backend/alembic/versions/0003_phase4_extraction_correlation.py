"""Phase 4 indicators, correlation_matches, and account_link_candidates tables.

Revision ID: 0003_phase4_extraction_correlation
Revises: 0002_phase2_conversations_policy
Create Date: 2026-12-26
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_phase4_extraction_correlation"
down_revision: Union[str, None] = "0002_phase2_conversations_policy"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "indicators",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("case_id", sa.Uuid(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("evidence_message_id", sa.Uuid(), sa.ForeignKey("evidence_messages.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("indicator_type", sa.String(length=32), nullable=False),
        sa.Column("raw_value", sa.Text(), nullable=False),
        sa.Column("normalized_value", sa.String(length=512), nullable=False),
        sa.Column("evidence_tag", sa.String(length=16), nullable=False),
        sa.Column("extraction_method", sa.String(length=32), nullable=False),
        sa.Column("is_valid_format", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("confidence", sa.Float(), nullable=False, server_default=sa.text("0.8")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_indicators_case_id", "indicators", ["case_id"])
    op.create_index("ix_indicators_conversation_id", "indicators", ["conversation_id"])
    op.create_index("ix_indicators_evidence_message_id", "indicators", ["evidence_message_id"])
    op.create_index("ix_indicators_indicator_type", "indicators", ["indicator_type"])
    op.create_index("ix_indicators_normalized_value", "indicators", ["normalized_value"])

    op.create_table(
        "correlation_matches",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("indicator_a_id", sa.Uuid(), sa.ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False),
        sa.Column("indicator_b_id", sa.Uuid(), sa.ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False),
        sa.Column("indicator_type", sa.String(length=32), nullable=False),
        sa.Column("match_type", sa.String(length=16), nullable=False),
        sa.Column("similarity_score", sa.Float(), nullable=False),
        sa.Column("cross_case", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("cross_platform", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_correlation_matches_indicator_a_id", "correlation_matches", ["indicator_a_id"])
    op.create_index("ix_correlation_matches_indicator_b_id", "correlation_matches", ["indicator_b_id"])
    op.create_index("ix_correlation_matches_match_type", "correlation_matches", ["match_type"])

    op.create_table(
        "account_link_candidates",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("conversation_a_id", sa.Uuid(), sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("conversation_b_id", sa.Uuid(), sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("match_basis", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("reviewed_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_account_link_candidates_conversation_a_id", "account_link_candidates", ["conversation_a_id"])
    op.create_index("ix_account_link_candidates_conversation_b_id", "account_link_candidates", ["conversation_b_id"])
    op.create_index("ix_account_link_candidates_status", "account_link_candidates", ["status"])


def downgrade() -> None:
    op.drop_table("account_link_candidates")
    op.drop_table("correlation_matches")
    op.drop_table("indicators")
