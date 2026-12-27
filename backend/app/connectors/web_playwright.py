import re
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urlparse

from app.connectors.base import (
    BaseConnector,
    ConnectorHealth,
    NormalizedAttachment,
    NormalizedMessage,
)
from app.models.connector import ConnectorStatus

_CAPTCHA_RE = re.compile(
    r"(recaptcha|hcaptcha|cf-turnstile|verify\s+you\s+are\s+human|i\s+am\s+not\s+a\s+robot|captcha)",
    re.IGNORECASE,
)
_RATE_LIMIT_RE = re.compile(
    r"(too\s+many\s+requests|rate\s+limit\s+exceeded|http\s*429|temporarily\s+blocked)",
    re.IGNORECASE,
)
_CHAT_BUTTON_NAME_RE = re.compile(r"(chat|support|message|help|talk\s+to\s+us|ask)", re.IGNORECASE)
_INPUT_SEMANTIC_RE = re.compile(r"(message|question|inquiry|chat|reply|type\s+your)", re.IGNORECASE)
_SUBMIT_NAME_RE = re.compile(r"(send|submit|ask|reply|contact)", re.IGNORECASE)


def detect_blocking_gate(page_text: str, has_password_input: bool, http_status: int = 200) -> Optional[str]:
    """
    Safety rule: Never bypass CAPTCHA, login walls, or rate limits.
    Returns a restriction reason string if the agent must stop immediately, else None.
    """
    if http_status == 429 or _RATE_LIMIT_RE.search(page_text):
        return "Rate limit detected (HTTP 429 / banner). Stopping without retry bypass."
    if _CAPTCHA_RE.search(page_text):
        return "CAPTCHA or human-verification gate detected. Stopping immediately."
    if has_password_input:
        return "Login / password wall detected. Stopping without attempting authentication."
    return None


def is_url_allowed(target_url: str, allowed_hosts: set[str]) -> bool:
    """Enforce that Playwright only visits explicitly approved test hosts/files."""
    parsed = urlparse(target_url)
    if parsed.scheme == "file":
        return True
    host = (parsed.hostname or "").lower()
    return host in {h.lower() for h in allowed_hosts}


class PlaywrightWebConnector(BaseConnector):
    """
    Generic Playwright web connector that discovers chat widgets and contact forms
    using semantic ARIA roles, labels, and placeholders — ZERO site-specific selectors.
    """

    platform = "web"

    def __init__(self, allowed_hosts: Optional[set[str]] = None) -> None:
        self.allowed_hosts = allowed_hosts or {"localhost", "127.0.0.1"}

    def restrictions(self) -> list[str]:
        return [
            "Zero CAPTCHA, login, or rate-limit bypasses allowed — stops and reports Restricted.",
            "Restricted to approved test domains/local demo sites only.",
            "Uses generic semantic locators (ARIA roles/labels/placeholders) — no site-specific selectors.",
            "All scraped web content is treated as untrusted data.",
        ]

    async def connect(self) -> ConnectorHealth:
        try:
            import playwright.async_api  # noqa: F401
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.LIVE.value,
                status_reason="Playwright runtime available for approved local test shops.",
                restrictions=self.restrictions(),
            )
        except Exception as exc:
            return ConnectorHealth(
                platform=self.platform,
                status=ConnectorStatus.ERROR.value,
                status_reason=f"Playwright not installed: {exc}",
                restrictions=self.restrictions(),
            )

    async def status(self) -> ConnectorHealth:
        return await self.connect()

    async def discover_and_send(self, url: str, message_text: str) -> dict[str, Any]:
        """
        Navigate to an approved URL, check for CAPTCHA/login/rate limits,
        generically locate a chat widget or contact form, submit message,
        and return any observed reply text as untrusted data.
        """
        if not is_url_allowed(url, self.allowed_hosts):
            return {
                "status": ConnectorStatus.RESTRICTED.value,
                "reason": f"Host not in approved allowlist: {url}",
                "surface_type": None,
                "observed_replies": [],
            }

        from playwright.async_api import async_playwright

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            try:
                resp = await page.goto(url, wait_until="domcontentloaded", timeout=15000)
                http_status = resp.status if resp else 200
                body_text = await page.inner_text("body")
                has_pw = (await page.locator('input[type="password"]').count()) > 0

                blocked_reason = detect_blocking_gate(body_text, has_pw, http_status)
                if blocked_reason:
                    return {
                        "status": ConnectorStatus.RESTRICTED.value,
                        "reason": blocked_reason,
                        "surface_type": None,
                        "observed_replies": [],
                    }

                surface_type = "contact_form"
                # Heuristic 1: Try opening a floating chat widget if no message input is visible yet
                msg_input = await self._find_message_input(page)
                if msg_input is None:
                    launcher = page.get_by_role("button", name=_CHAT_BUTTON_NAME_RE)
                    if await launcher.count() > 0:
                        await launcher.first.click()
                        surface_type = "chat_widget"
                        await page.wait_for_timeout(200)
                        msg_input = await self._find_message_input(page)

                if msg_input is None:
                    return {
                        "status": ConnectorStatus.ERROR.value,
                        "reason": "No generic chat widget or contact form input found.",
                        "surface_type": None,
                        "observed_replies": [],
                    }

                await msg_input.fill(message_text)

                submit_btn = page.get_by_role("button", name=_SUBMIT_NAME_RE)
                if await submit_btn.count() > 0:
                    await submit_btn.first.click()
                else:
                    await msg_input.press("Enter")

                await page.wait_for_timeout(500)
                after_text = await page.inner_text("body")
                return {
                    "status": ConnectorStatus.LIVE.value,
                    "reason": f"Submitted message via generic {surface_type}.",
                    "surface_type": surface_type,
                    "observed_replies": [after_text[:2000]],
                }
            finally:
                await browser.close()

    async def _find_message_input(self, page):
        # 1. Semantic label match
        by_label = page.get_by_label(_INPUT_SEMANTIC_RE)
        if await by_label.count() > 0 and await by_label.first.is_visible():
            return by_label.first
        # 2. Placeholder match
        by_placeholder = page.get_by_placeholder(_INPUT_SEMANTIC_RE)
        if await by_placeholder.count() > 0 and await by_placeholder.first.is_visible():
            return by_placeholder.first
        # 3. Any visible textarea
        textareas = page.locator("textarea")
        if await textareas.count() > 0 and await textareas.first.is_visible():
            return textareas.first
        return None

    async def receive(self, payload: Optional[dict[str, Any]] = None) -> list[NormalizedMessage]:
        return []

    async def send(
        self,
        thread_id: str,
        text: str,
        attachments: Optional[list[NormalizedAttachment]] = None,
    ) -> NormalizedMessage:
        result = await self.discover_and_send(thread_id, text)
        if result["status"] != ConnectorStatus.LIVE.value:
            raise RuntimeError(result["reason"])
        return NormalizedMessage(
            external_thread_id=thread_id,
            platform_message_id=f"web_{int(datetime.now(timezone.utc).timestamp())}",
            direction="outbound",
            sender_external_id="playwright_agent",
            body_text=text,
            timestamp=datetime.now(timezone.utc),
            raw_payload=result,
        )

    async def history(self, thread_id: str, limit: int = 50) -> list[NormalizedMessage]:
        return []

    async def attachments(self, external_attachment_id: str) -> NormalizedAttachment:
        raise NotImplementedError("Web connector does not support direct attachment downloads.")
