from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class NormalizedAttachment:
    filename: str
    mime_type: str
    byte_size: int
    external_id: Optional[str] = None
    content_bytes: Optional[bytes] = None
    sha256_hash: Optional[str] = None


@dataclass
class NormalizedMessage:
    external_thread_id: str
    platform_message_id: str
    direction: str  # inbound | outbound
    sender_external_id: str
    body_text: str
    timestamp: datetime
    raw_payload: dict[str, Any] = field(default_factory=dict)
    attachments: list[NormalizedAttachment] = field(default_factory=list)


@dataclass
class ConnectorHealth:
    platform: str
    status: str  # live | restricted | pending_approval | error | disconnected
    status_reason: str
    is_simulator: bool = False
    restrictions: list[str] = field(default_factory=list)


class BaseConnector(ABC):
    """
    Common connector interface.
    Agents MUST never call platform APIs directly — all I/O goes through BaseConnector.
    """

    platform: str

    @abstractmethod
    async def connect(self) -> ConnectorHealth:
        """Initialize connection and validate credentials."""

    @abstractmethod
    async def receive(self, payload: Optional[dict[str, Any]] = None) -> list[NormalizedMessage]:
        """Receive and normalize incoming messages from webhook payload or polling."""

    @abstractmethod
    async def send(
        self,
        thread_id: str,
        text: str,
        attachments: Optional[list[NormalizedAttachment]] = None,
    ) -> NormalizedMessage:
        """Send an approved, policy-gate-checked message."""

    @abstractmethod
    async def history(self, thread_id: str, limit: int = 50) -> list[NormalizedMessage]:
        """Retrieve conversation history if supported by the platform API."""

    @abstractmethod
    async def status(self) -> ConnectorHealth:
        """Return honest live health status without faking connectivity."""

    @abstractmethod
    async def attachments(self, external_attachment_id: str) -> NormalizedAttachment:
        """Download or resolve attachment bytes for evidence hashing."""

    @abstractmethod
    def restrictions(self) -> list[str]:
        """Document platform API rate limits, approval gates, or unsupported capabilities."""
