import hashlib
import hmac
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
from app.security.hashing import sha256_bytes

GRAPH_API_BASE = "https://graph.facebook.com"


def verify_meta_webhook_signature(
    raw_body: bytes,
    signature_header: Optional[str],
    app_secret: str,
) -> bool:
    """
    Verify Meta X-Hub-Signature-256 header against raw request body bytes
    using HMAC-SHA256 and constant-time comparison.
    """
    if not app_secret or not signature_header:
        return False
    if not signature_header.startswith("sha256="):
        return False
    expected_hex = hmac.new(
        app_secret.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()
    provided_hex = signature_header[len("sha256=") :].strip()
    return hmac.compare_digest(provided_hex, expected_hex)


class WhatsAppConnector(BaseConnector):
    """
    Live Meta WhatsApp Business Cloud API connector (test numbers / sandbox).
    Follows official Graph API endpoints:
    - GET /{api_version}/{phone_number_id} (health check)
    - POST /{api_version}/{phone_number_id}/messages (sendMessage)
    - GET /{api_version}/{media_id} + Bearer download (media)
    - Webhook payload parsing (entry[].changes[].value.messages[])
    """

    platform = "whatsapp"

    def __init__(
        self,
        access_token: str,
        phone_number_id: str,
        api_version: str = "v21.0",
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.access_token = access_token.strip()
        self.phone_number_id = phone_number_id.strip()
        self.api_version = api_version.strip() or "v21.0"
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=20.0, transport=self._transport)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

    def _graph_url(self, path: str) -> str:
        return f"{GRAPH_API_BASE}/{self.api_version}/{path.lstrip('/')}"

    def restrictions(self) -> list[str]:
        return [
            "Sandbox demo uses Meta Developer test numbers and allowlisted recipient numbers.",
            "24-hour customer service window applies to free-form outbound replies.",
            "Outside the 24-hour window, only pre-approved message templates are allowed.",
            "Cloud API does not expose historical chat fetch; history comes from append-only evidence_messages.",
            "Webhook requires HTTPS endpoint and X-Hub-Signature-256 verification.",
        ]

    async def connect(self) -> ConnectorHealth:
        if not self.access_token or not self.phone_number_id:
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.PENDING_APPROVAL.value,
                status_reason="WHATSAPP_ACCESS_TOKEN or WHATSAPP_PHONE_NUMBER_ID is missing in .env.",
                restrictions=self.restrictions(),
            )
        try:
            async with self._client() as client:
                resp = await client.get(
                    self._graph_url(self.phone_number_id),
                    headers=self._headers(),
                    params={"fields": "display_phone_number,verified_name"},
                )
                data = resp.json()
            if resp.status_code == 200 and "id" in data:
                display = data.get("display_phone_number") or self.phone_number_id
                return ConnectorHealth(
                    platform=self.platform,
                    status=ConnectorStatus.LIVE.value,
                    status_reason=f"Connected to WhatsApp Cloud API number {display}.",
                    restrictions=self.restrictions(),
                )
            err_msg = data.get("error", {}).get("message", resp.status_code)
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.ERROR.value,
                status_reason=f"WhatsApp health check failed: {err_msg}",
                restrictions=self.restrictions(),
            )
        except Exception as exc:
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.ERROR.value,
                status_reason=f"WhatsApp connection error: {exc}",
                restrictions=self.restrictions(),
            )

    async def status(self) -> ConnectorHealth:
        return await self.connect()

    async def receive(self, payload: Optional[dict[str, Any]] = None) -> list[NormalizedMessage]:
        if not payload or payload.get("object") != "whatsapp_business_account":
            return []

        messages: list[NormalizedMessage] = []
        for entry in payload.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                if not isinstance(value, dict):
                    continue
                for msg in value.get("messages", []):
                    wa_from = str(msg.get("from", ""))
                    if not wa_from:
                        continue
                    msg_type = msg.get("type", "text")
                    text = ""
                    attachments: list[NormalizedAttachment] = []

                    if msg_type == "text":
                        text = str(msg.get("text", {}).get("body", ""))
                    elif msg_type in ("image", "document", "audio", "video"):
                        media = msg.get(msg_type, {})
                        text = str(media.get("caption", f"[{msg_type} attachment]"))
                        if media.get("id"):
                            attachments.append(
                                NormalizedAttachment(
                                    filename=media.get("filename", f"wa_{msg.get('id', 'media')}"),
                                    mime_type=media.get("mime_type", "application/octet-stream"),
                                    byte_size=0,
                                    external_id=str(media["id"]),
                                    sha256_hash=media.get("sha256"),
                                )
                            )
                    else:
                        text = f"[Unsupported WhatsApp message type: {msg_type}]"

                    ts_raw = msg.get("timestamp")
                    ts = (
                        datetime.fromtimestamp(int(ts_raw), tz=timezone.utc)
                        if ts_raw and str(ts_raw).isdigit()
                        else datetime.now(timezone.utc)
                    )

                    messages.append(
                        NormalizedMessage(
                            external_thread_id=wa_from,
                            platform_message_id=str(msg.get("id", "")),
                            direction="inbound",
                            sender_external_id=wa_from,
                            body_text=text,
                            timestamp=ts,
                            raw_payload=msg,
                            attachments=attachments,
                        )
                    )
        return messages

    async def send(
        self,
        thread_id: str,
        text: str,
        attachments: Optional[list[NormalizedAttachment]] = None,
    ) -> NormalizedMessage:
        if not self.access_token or not self.phone_number_id:
            raise RuntimeError("WhatsApp Cloud API credentials are not configured in .env.")
        if attachments:
            raise RuntimeError("Outbound WhatsApp attachments are disabled by default safety policy.")

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": thread_id,
            "type": "text",
            "text": {"preview_url": False, "body": text},
        }
        async with self._client() as client:
            resp = await client.post(
                self._graph_url(f"{self.phone_number_id}/messages"),
                headers=self._headers(),
                json=payload,
            )
            data = resp.json()

        if resp.status_code not in (200, 201):
            err_msg = data.get("error", {}).get("message", resp.status_code)
            raise RuntimeError(f"WhatsApp sendMessage failed: {err_msg}")

        msg_id = ""
        if isinstance(data.get("messages"), list) and data["messages"]:
            msg_id = str(data["messages"][0].get("id", ""))

        return NormalizedMessage(
            external_thread_id=str(thread_id),
            platform_message_id=msg_id,
            direction="outbound",
            sender_external_id=self.phone_number_id,
            body_text=text,
            timestamp=datetime.now(timezone.utc),
            raw_payload=data,
        )

    async def history(self, thread_id: str, limit: int = 50) -> list[NormalizedMessage]:
        # WhatsApp Cloud API does not provide chat history retrieval.
        return []

    async def attachments(self, external_attachment_id: str) -> NormalizedAttachment:
        if not self.access_token:
            raise RuntimeError("WHATSAPP_ACCESS_TOKEN is not configured in .env.")

        async with self._client() as client:
            meta_resp = await client.get(
                self._graph_url(external_attachment_id),
                headers={"Authorization": f"Bearer {self.access_token}"},
            )
            meta_resp.raise_for_status()
            meta = meta_resp.json()
            media_url = meta["url"]
            mime_type = meta.get("mime_type", "application/octet-stream")

            dl_resp = await client.get(
                media_url,
                headers={"Authorization": f"Bearer {self.access_token}"},
            )
            dl_resp.raise_for_status()
            content = dl_resp.content

        return NormalizedAttachment(
            filename=f"wa_{external_attachment_id}",
            mime_type=mime_type,
            byte_size=len(content),
            external_id=external_attachment_id,
            content_bytes=content,
            sha256_hash=sha256_bytes(content),
        )
