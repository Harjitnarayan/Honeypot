from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from app.connectors.base import (
    BaseConnector,
    ConnectorHealth,
    NormalizedAttachment,
    NormalizedMessage,
)
from app.models.connector import ConnectorStatus

GRAPH_API_BASE = "https://graph.facebook.com"


class MessengerConnector(BaseConnector):
    """
    Meta Messenger Platform connector (Graph API).
    Never fakes live status: reports Restricted until pages_messaging & Meta App Review
    are approved and a valid Page Access Token is supplied via .env.
    """

    platform = "messenger"

    def __init__(
        self,
        page_access_token: str = "",
        api_version: str = "v21.0",
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.page_access_token = page_access_token.strip()
        self.api_version = api_version.strip() or "v21.0"
        self._transport = transport

    def restrictions(self) -> list[str]:
        return [
            "Requires Meta App Review approval for pages_messaging, pages_manage_metadata, and pages_read_engagement.",
            "Standard 24-hour messaging window applies after last user message.",
            "Without App Review, only app testers/admins can exchange messages.",
            "Webhook POST payloads must be verified with X-Hub-Signature-256.",
        ]

    async def connect(self) -> ConnectorHealth:
        if not self.page_access_token:
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.RESTRICTED.value,
                status_reason="MESSENGER_PAGE_ACCESS_TOKEN not configured; requires Meta App Review (pages_messaging).",
                restrictions=self.restrictions(),
            )
        try:
            async with httpx.AsyncClient(timeout=15.0, transport=self._transport) as client:
                resp = await client.get(
                    f"{GRAPH_API_BASE}/{self.api_version}/me",
                    params={"access_token": self.page_access_token, "fields": "id,name"},
                )
            if resp.status_code == 200:
                return ConnectorHealth(
                    platform=self.platform,
                    status=ConnectorStatus.PENDING_APPROVAL.value,
                    status_reason="Token valid, awaiting Meta App Review verification for live external users.",
                    restrictions=self.restrictions(),
                )
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.ERROR.value,
                status_reason=f"Graph API returned HTTP {resp.status_code} validating Page token.",
                restrictions=self.restrictions(),
            )
        except Exception as exc:
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.ERROR.value,
                status_reason=f"Messenger connection error: {exc}",
                restrictions=self.restrictions(),
            )

    async def status(self) -> ConnectorHealth:
        return await self.connect()

    async def receive(self, payload: Optional[dict[str, Any]] = None) -> list[NormalizedMessage]:
        if not payload or payload.get("object") != "page":
            return []
        out: list[NormalizedMessage] = []
        for entry in payload.get("entry", []):
            for event in entry.get("messaging", []):
                msg = event.get("message")
                if not msg or not msg.get("text"):
                    continue
                sender_id = str(event.get("sender", {}).get("id", ""))
                ts_ms = event.get("timestamp")
                ts = (
                    datetime.fromtimestamp(int(ts_ms) / 1000.0, tz=timezone.utc)
                    if ts_ms
                    else datetime.now(timezone.utc)
                )
                out.append(
                    NormalizedMessage(
                        external_thread_id=sender_id,
                        platform_message_id=str(msg.get("mid", "")),
                        direction="inbound",
                        sender_external_id=sender_id,
                        body_text=str(msg["text"]),
                        timestamp=ts,
                        raw_payload=event,
                    )
                )
        return out

    async def send(
        self,
        thread_id: str,
        text: str,
        attachments: Optional[list[NormalizedAttachment]] = None,
    ) -> NormalizedMessage:
        if not self.page_access_token:
            raise RuntimeError("Messenger is Restricted: missing MESSENGER_PAGE_ACCESS_TOKEN.")
        async with httpx.AsyncClient(timeout=20.0, transport=self._transport) as client:
            resp = await client.post(
                f"{GRAPH_API_BASE}/{self.api_version}/me/messages",
                params={"access_token": self.page_access_token},
                json={
                    "recipient": {"id": thread_id},
                    "messaging_type": "RESPONSE",
                    "message": {"text": text},
                },
            )
            data = resp.json()
        if resp.status_code != 200:
            raise RuntimeError(f"Messenger send failed: {data.get('error', {}).get('message', resp.status_code)}")
        return NormalizedMessage(
            external_thread_id=thread_id,
            platform_message_id=str(data.get("message_id", "")),
            direction="outbound",
            sender_external_id="page",
            body_text=text,
            timestamp=datetime.now(timezone.utc),
            raw_payload=data,
        )

    async def history(self, thread_id: str, limit: int = 50) -> list[NormalizedMessage]:
        return []

    async def attachments(self, external_attachment_id: str) -> NormalizedAttachment:
        raise NotImplementedError("Messenger attachment download requires approved App Review token.")
