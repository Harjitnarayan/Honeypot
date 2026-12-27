import enum
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PlatformType(str, enum.Enum):
    TELEGRAM = "telegram"
    WHATSAPP = "whatsapp"
    WEB = "web"
    MESSENGER = "messenger"
    INSTAGRAM = "instagram"
    X = "x"


class ConnectorStatus(str, enum.Enum):
    LIVE = "live"
    RESTRICTED = "restricted"
    PENDING_APPROVAL = "pending_approval"
    ERROR = "error"
    DISCONNECTED = "disconnected"


class PlatformAccount(Base):
    __tablename__ = "platform_accounts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("cases.id", ondelete="SET NULL"), nullable=True, index=True
    )
    platform: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    external_account_id: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    is_test_account: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_simulator: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    credentials_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ConnectorStatus.PENDING_APPROVAL.value
    )
    status_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    restrictions_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    last_health_check_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
