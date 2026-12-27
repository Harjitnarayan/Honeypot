import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, DateTime, ForeignKey, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("platform_accounts.id"), nullable=False, index=True
    )
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    external_thread_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    target_identifier: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    target_display_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    control_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="paused")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="paused")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    last_message_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class EvidenceMessage(Base):
    """
    Append-only raw evidence table. Stored separately from AI outputs.
    Protected by PostgreSQL BEFORE UPDATE/DELETE trigger in migration 0001.
    """

    __tablename__ = "evidence_messages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("conversations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    platform_message_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)  # inbound | outbound
    sender_role: Mapped[str] = mapped_column(String(32), nullable=False)  # suspect | agent | human_investigator
    sender_external_id: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    body_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    raw_payload_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    message_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    received_or_sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class EvidenceAttachment(Base):
    """Append-only evidence attachment metadata. SHA-256 verified."""

    __tablename__ = "evidence_attachments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    evidence_message_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("evidence_messages.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False, default="application/octet-stream")
    byte_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
