import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Indicator(Base):
    """
    Extracted indicator linked back to its exact append-only evidence_messages.id.
    Tagged as observed | claimed | inferred.
    """

    __tablename__ = "indicators"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_message_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("evidence_messages.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    indicator_type: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # name | phone | email | handle | upi_id | bank_account | ifsc | crypto_wallet | url | location
    raw_value: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_value: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    evidence_tag: Mapped[str] = mapped_column(String(16), nullable=False)  # observed | claimed | inferred
    extraction_method: Mapped[str] = mapped_column(String(32), nullable=False)  # regex | validator | llm | regex+llm
    is_valid_format: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.8)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class CorrelationMatch(Base):
    """Exact or fuzzy match between two extracted indicators across chats/platforms/cases."""

    __tablename__ = "correlation_matches"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    indicator_a_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    indicator_b_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    indicator_type: Mapped[str] = mapped_column(String(32), nullable=False)
    match_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # exact | fuzzy
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    cross_case: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cross_platform: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class AccountLinkCandidate(Base):
    """
    Proposed link between two conversations based on CorrelationMatch evidence.
    NEVER auto-merged; investigator must explicitly approve or reject.
    """

    __tablename__ = "account_link_candidates"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_a_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    conversation_b_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_basis: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # list of match IDs
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="pending", index=True
    )  # pending | approved | rejected
    reviewed_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("users.id"), nullable=True
    )
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class SuspectProfile(Base):
    """Evidence-linked suspect profile generated from indicators, messages, and approved links."""

    __tablename__ = "suspect_profiles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    profile_label: Mapped[str] = mapped_column(String(255), nullable=False)
    fraud_category: Mapped[str] = mapped_column(String(100), nullable=False, default="unclassified")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    evidence_refs: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    contradictions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    open_questions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    approved_conversation_ids: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    generation_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="deterministic")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
