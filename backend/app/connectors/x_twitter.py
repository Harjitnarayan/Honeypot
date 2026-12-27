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

X_API_BASE = "https://api.x.com/2"


class XTwitterConnector(BaseConnector):
    """
    X (Twitter) API v2 Direct Messages connector.
    Per official X API docs:
    - Free tier has NO Direct Message access.
    - App-only Bearer token CANNOT call dm_events endpoints; OAuth 2.0 user-context
      token with dm.read / dm.write scopes is required.
    - Tight rate limit: 15 requests / 15 min per user; 30-day rolling history window.
    """

    platform = "x"

    def __init__(
        self,
        user_access_token: str = "",
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.user_access_token = user_access_token.strip()
        self._transport = transport

    def restrictions(self) -> list[str]:
        return [
            "Free tier cannot read or send Direct Messages (Pay-Per-Use / Basic / Pro+ tier required).",
            "App-only Bearer token is rejected; OAuth 2.0 user-context token with dm.read/dm.write required.",
            "Rate limit: ~15 requests per 15 minutes per user on GET /2/dm_events.",
            "Historical DM retrieval is limited to a rolling 30-day window.",
        ]

    async def connect(self) -> ConnectorHealth:
        if not self.user_access_token:
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.RESTRICTED.value,
                status_reason=(
                    "X_ACCESS_TOKEN (OAuth 2.0 user-context with dm.read/dm.write) is not configured. "
                    "X API Free tier does not support Direct Messages."
                ),
                restrictions=self.restrictions(),
            )
        try:
            async with httpx.AsyncClient(timeout=15.0, transport=self._transport) as client:
                resp = await client.get(
                    f"{X_API_BASE}/dm_events",
                    headers={"Authorization": f"Bearer {self.user_access_token}"},
                    params={"max_results": 1},
                )
            if resp.status_code == 200:
                return ConnectorHealth(
                    platform=self.platform,
                    status=ConnectorStatus.LIVE.value,
                    status_reason="X API v2 dm_events access verified.",
                    restrictions=self.restrictions(),
                )
            if resp.status_code in (401, 403):
                return ConnectorHealth(
                    platform=self.platform,
                    status=ConnectorStatus.RESTRICTED.value,
                    status_reason=f"X API returned HTTP {resp.status_code}: insufficient tier or OAuth DM scopes.",
                    restrictions=self.restrictions(),
                )
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.ERROR.value,
                status_reason=f"X API returned HTTP {resp.status_code}.",
                restrictions=self.restrictions(),
            )
        except Exception as exc:
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.ERROR.value,
                status_reason=f"X API connection error: {exc}",
                restrictions=self.restrictions(),
            )

    async def status(self) -> ConnectorHealth:
        return await self.connect()

    async def receive(self, payload: Optional[dict[str, Any]] = None) -> list[NormalizedMessage]:
        if not self.user_access_token:
            return []
        async with httpx.AsyncClient(timeout=20.0, transport=self._transport) as client:
            resp = await client.get(
                f"{X_API_BASE}/dm_events",
                headers={"Authorization": f"Bearer {self.user_access_token}"},
                params={"event_types": "MessageCreate", "dm_event.fields": "created_at,sender_id,dm_conversation_id"},
            )
            if resp.status_code != 200:
                raise RuntimeError(f"X dm_events failed with HTTP {resp.status_code}")
            data = resp.json()

        out: list[NormalizedMessage] = []
        for ev in data.get("data", []):
            created = ev.get("created_at")
            ts = (
                datetime.fromisoformat(created.replace("Z", "+00:00"))
                if created
                else datetime.now(timezone.utc)
            )
            out.append(
                NormalizedMessage(
                    external_thread_id=str(ev.get("dm_conversation_id", "")),
                    platform_message_id=str(ev.get("id", "")),
                    direction="inbound",
                    sender_external_id=str(ev.get("sender_id", "")),
                    body_text=str(ev.get("text", "")),
                    timestamp=ts,
                    raw_payload=ev,
                )
            )
        return out

    async def send(
        self,
        thread_id: str,
        text: str,
        attachments: Optional[list[NormalizedAttachment]] = None,
    ) -> NormalizedMessage:
        if not self.user_access_token:
            raise RuntimeError("X DM connector is Restricted: OAuth user-context token missing.")
        async with httpx.AsyncClient(timeout=20.0, transport=self._transport) as client:
            resp = await client.post(
                f"{X_API_BASE}/dm_conversations/with/{thread_id}/messages",
                headers={"Authorization": f"Bearer {self.user_access_token}"},
                json={"text": text},
            )
            data = resp.json()
        if resp.status_code not in (200, 201):
            raise RuntimeError(f"X send DM failed: HTTP {resp.status_code}")
        return NormalizedMessage(
            external_thread_id=thread_id,
            platform_message_id=str(data.get("data", {}).get("dm_event_id", "")),
            direction="outbound",
            sender_external_id="x_user",
            body_text=text,
            timestamp=datetime.now(timezone.utc),
            raw_payload=data,
        )

    async def history(self, thread_id: str, limit: int = 50) -> list[NormalizedMessage]:
        return await self.receive()

    async def attachments(self, external_attachment_id: str) -> NormalizedAttachment:
        raise NotImplementedError("X DM attachment downloads require paid API access and media scopes.")
