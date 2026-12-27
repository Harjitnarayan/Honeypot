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

TELEGRAM_API_BASE = "https://api.telegram.org"


def verify_telegram_webhook_secret(header_value: Optional[str], expected_secret: str) -> bool:
    """Verify X-Telegram-Bot-Api-Secret-Token using constant-time comparison."""
    if not expected_secret:
        return False
    if not header_value:
        return False
    return hmac.compare_digest(header_value, expected_secret)


class TelegramConnector(BaseConnector):
    """
    Live Telegram Bot API connector using official HTTPS endpoints:
    - getMe
    - getUpdates / webhook Update JSON
    - sendMessage
    - getFile + file download
    """

    platform = "telegram"

    def __init__(
        self,
        bot_token: str,
        webhook_secret: str = "",
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.bot_token = bot_token.strip()
        self.webhook_secret = webhook_secret.strip()
        self._transport = transport
        self._last_update_offset: Optional[int] = None

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=20.0, transport=self._transport)

    def _url(self, method: str) -> str:
        return f"{TELEGRAM_API_BASE}/bot{self.bot_token}/{method}"

    def _file_url(self, file_path: str) -> str:
        return f"{TELEGRAM_API_BASE}/file/bot{self.bot_token}/{file_path}"

    def restrictions(self) -> list[str]:
        return [
            "Bot cannot initiate DMs; consenting test user must message the bot first.",
            "getUpdates (polling) and setWebhook are mutually exclusive.",
            "Bot API does not provide a method to fetch prior chat history.",
            "Telegram enforces per-chat and global sendMessage rate limits.",
        ]

    async def connect(self) -> ConnectorHealth:
        if not self.bot_token:
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.PENDING_APPROVAL.value,
                status_reason="TELEGRAM_BOT_TOKEN is not configured in .env.",
                restrictions=self.restrictions(),
            )
        try:
            async with self._client() as client:
                resp = await client.get(self._url("getMe"))
                data = resp.json()
            if resp.status_code == 200 and data.get("ok"):
                username = data.get("result", {}).get("username", "unknown")
                return ConnectorHealth(
                    platform=self.platform,
                    status=ConnectorStatus.LIVE.value,
                    status_reason=f"Connected to Telegram Bot @{username}.",
                    restrictions=self.restrictions(),
                )
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.ERROR.value,
                status_reason=f"Telegram getMe failed: {data.get('description', resp.status_code)}",
                restrictions=self.restrictions(),
            )
        except Exception as exc:
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.ERROR.value,
                status_reason=f"Telegram connection error: {exc}",
                restrictions=self.restrictions(),
            )

    async def status(self) -> ConnectorHealth:
        return await self.connect()

    def _parse_update(self, update: dict[str, Any]) -> Optional[NormalizedMessage]:
        msg = update.get("message") or update.get("edited_message")
        if not msg:
            return None

        chat = msg.get("chat", {})
        sender = msg.get("from", {})
        chat_id = str(chat.get("id", ""))
        if not chat_id:
            return None

        text = msg.get("text") or msg.get("caption") or ""
        ts_raw = msg.get("date")
        ts = (
            datetime.fromtimestamp(ts_raw, tz=timezone.utc)
            if isinstance(ts_raw, (int, float))
            else datetime.now(timezone.utc)
        )

        attachments: list[NormalizedAttachment] = []
        if "document" in msg and isinstance(msg["document"], dict):
            doc = msg["document"]
            attachments.append(
                NormalizedAttachment(
                    filename=doc.get("file_name", "telegram_document"),
                    mime_type=doc.get("mime_type", "application/octet-stream"),
                    byte_size=int(doc.get("file_size", 0)),
                    external_id=doc.get("file_id"),
                )
            )
        elif "photo" in msg and isinstance(msg["photo"], list) and msg["photo"]:
            largest = msg["photo"][-1]
            attachments.append(
                NormalizedAttachment(
                    filename=f"photo_{msg.get('message_id', 'x')}.jpg",
                    mime_type="image/jpeg",
                    byte_size=int(largest.get("file_size", 0)),
                    external_id=largest.get("file_id"),
                )
            )

        sender_ext = (
            f"@{sender['username']}"
            if sender.get("username")
            else str(sender.get("id", chat_id))
        )

        return NormalizedMessage(
            external_thread_id=chat_id,
            platform_message_id=str(msg.get("message_id", "")),
            direction="inbound",
            sender_external_id=sender_ext,
            body_text=text,
            timestamp=ts,
            raw_payload=update,
            attachments=attachments,
        )

    async def receive(self, payload: Optional[dict[str, Any]] = None) -> list[NormalizedMessage]:
        if payload is not None:
            parsed = self._parse_update(payload)
            return [parsed] if parsed else []

        if not self.bot_token:
            return []

        params: dict[str, Any] = {"timeout": 1}
        if self._last_update_offset is not None:
            params["offset"] = self._last_update_offset

        async with self._client() as client:
            resp = await client.get(self._url("getUpdates"), params=params)
            data = resp.json()

        if resp.status_code != 200 or not data.get("ok"):
            raise RuntimeError(f"Telegram getUpdates failed: {data.get('description', resp.status_code)}")

        messages: list[NormalizedMessage] = []
        for upd in data.get("result", []):
            update_id = upd.get("update_id")
            if isinstance(update_id, int):
                self._last_update_offset = update_id + 1
            parsed = self._parse_update(upd)
            if parsed:
                messages.append(parsed)
        return messages

    async def send(
        self,
        thread_id: str,
        text: str,
        attachments: Optional[list[NormalizedAttachment]] = None,
    ) -> NormalizedMessage:
        if not self.bot_token:
            raise RuntimeError("TELEGRAM_BOT_TOKEN is not configured in .env.")
        if attachments:
            raise RuntimeError("Outbound Telegram attachments are disabled by default safety policy.")

        async with self._client() as client:
            resp = await client.post(
                self._url("sendMessage"),
                json={"chat_id": thread_id, "text": text},
            )
            data = resp.json()

        if resp.status_code != 200 or not data.get("ok"):
            raise RuntimeError(f"Telegram sendMessage failed: {data.get('description', resp.status_code)}")

        result = data.get("result", {})
        ts_raw = result.get("date")
        ts = (
            datetime.fromtimestamp(ts_raw, tz=timezone.utc)
            if isinstance(ts_raw, (int, float))
            else datetime.now(timezone.utc)
        )
        return NormalizedMessage(
            external_thread_id=str(thread_id),
            platform_message_id=str(result.get("message_id", "")),
            direction="outbound",
            sender_external_id="bot",
            body_text=text,
            timestamp=ts,
            raw_payload=data,
        )

    async def history(self, thread_id: str, limit: int = 50) -> list[NormalizedMessage]:
        # Official Telegram Bot API does not expose historical message retrieval.
        # History is always read from our append-only evidence_messages table.
        return []

    async def attachments(self, external_attachment_id: str) -> NormalizedAttachment:
        if not self.bot_token:
            raise RuntimeError("TELEGRAM_BOT_TOKEN is not configured in .env.")

        async with self._client() as client:
            meta_resp = await client.get(
                self._url("getFile"), params={"file_id": external_attachment_id}
            )
            meta = meta_resp.json()
            if meta_resp.status_code != 200 or not meta.get("ok"):
                raise RuntimeError(f"Telegram getFile failed: {meta.get('description', meta_resp.status_code)}")

            file_info = meta["result"]
            file_path = file_info["file_path"]
            dl_resp = await client.get(self._file_url(file_path))
            dl_resp.raise_for_status()
            content = dl_resp.content

        return NormalizedAttachment(
            filename=file_path.split("/")[-1],
            mime_type=dl_resp.headers.get("content-type", "application/octet-stream"),
            byte_size=len(content),
            external_id=external_attachment_id,
            content_bytes=content,
            sha256_hash=sha256_bytes(content),
        )
