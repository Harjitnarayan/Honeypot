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


class InstagramConnector(BaseConnector):
    """
    Instagram Messaging API connector (Graph API).
    Never fakes live status: reports Restricted without a linked IG Professional account,
    instagram_manage_messages App Review approval, and token in .env.
    """

    platform = "instagram"

    def __init__(
        self,
        access_token: str = "",
        api_version: str = "v21.0",
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.access_token = access_token.strip()
        self.api_version = api_version.strip() or "v21.0"
        self._transport = transport

    def restrictions(self) -> list[str]:
        return [
            "Requires an Instagram Business/Creator account linked to a Facebook Page.",
            "Requires Meta App Review for instagram_manage_messages, instagram_basic, and pages_manage_metadata.",
            "Standard 24-hour messaging window applies after last user message.",
            "Webhook POST payloads must be verified with X-Hub-Signature-256.",
        ]

    async def connect(self) -> ConnectorHealth:
        if not self.access_token:
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.RESTRICTED.value,
                status_reason="INSTAGRAM_ACCESS_TOKEN not configured; requires Professional IG account + Meta App Review.",
                restrictions=self.restrictions(),
            )
        try:
            async with httpx.AsyncClient(timeout=15.0, transport=self._transport) as client:
                resp = await client.get(
                    f"{GRAPH_API_BASE}/{self.api_version}/me",
                    params={"access_token": self.access_token, "fields": "id,username"},
                )
            if resp.status_code == 200:
                return ConnectorHealth(
                    platform=self.platform,
                    status=ConnectorStatus.PENDING_APPROVAL.value,
                    status_reason="Token valid, awaiting instagram_manage_messages App Review for external users.",
                    restrictions=self.restrictions(),
                )
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.ERROR.value,
                status_reason=f"Graph API returned HTTP {resp.status_code} validating Instagram token.",
                restrictions=self.restrictions(),
            )
        except Exception as exc:
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.ERROR.value,
                status_reason=f"Instagram connection error: {exc}",
                restrictions=self.restrictions(),
            )

    async def status(self) -> ConnectorHealth:
        return await self.connect()

    async def receive(self, payload: Optional[dict[str, Any]] = None) -> list[NormalizedMessage]:
        if not payload or payload.get("object") != "instagram":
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
        if not self.access_token:
            raise RuntimeError("Instagram is Restricted: missing INSTAGRAM_ACCESS_TOKEN.")
        async with httpx.AsyncClient(timeout=20.0, transport=self._transport) as client:
            resp = await client.post(
                f"{GRAPH_API_BASE}/{self.api_version}/me/messages",
                params={"access_token": self.access_token},
                json={"recipient": {"id": thread_id}, "message": {"text": text}},
            )
            data = resp.json()
        if resp.status_code != 200:
            raise RuntimeError(f"Instagram send failed: {data.get('error', {}).get('message', resp.status_code)}")
        return NormalizedMessage(
            external_thread_id=thread_id,
            platform_message_id=str(data.get("message_id", "")),
            direction="outbound",
            sender_external_id="ig_business",
            body_text=text,
            timestamp=datetime.now(timezone.utc),
            raw_payload=data,
        )

    async def history(self, thread_id: str, limit: int = 50) -> list[NormalizedMessage]:
        return []

    async def attachments(self, external_attachment_id: str) -> NormalizedAttachment:
        raise NotImplementedError("Instagram attachment download requires approved App Review token.")
