from app.config import get_settings
from app.models.connector import ConnectorStatus
from app.schemas import ConnectorStatusResponse


def get_connector_registry_status() -> list[ConnectorStatusResponse]:
    """
    Honest connector registry.
    Never fakes live integrations: returns exact current phase status and
    missing credentials / platform approval restrictions.
    """
    settings = get_settings()

    telegram_configured = bool(settings.telegram_bot_token.strip())
    whatsapp_configured = bool(
        settings.whatsapp_access_token.strip() and settings.whatsapp_phone_number_id.strip()
    )
    messenger_configured = bool(settings.messenger_page_access_token.strip())
    instagram_configured = bool(settings.instagram_access_token.strip())
    x_configured = bool(settings.x_bearer_token.strip())

    return [
        ConnectorStatusResponse(
            platform="telegram",
            display_name="Telegram Bot API",
            status=(
                ConnectorStatus.LIVE.value
                if telegram_configured
                else ConnectorStatus.PENDING_APPROVAL.value
            ),
            status_reason=(
                "Live Phase 2 connector ready (token configured in .env). Run health check via getMe."
                if telegram_configured
                else "Connector built (Phase 2). Set TELEGRAM_BOT_TOKEN in .env to go live."
            ),
            is_simulator=False,
            is_configured=telegram_configured,
            restrictions=[
                "Bot cannot initiate DMs; consenting test user must message bot first.",
                "getUpdates (polling) and setWebhook are mutually exclusive.",
                "Bot API does not expose historical message fetch.",
                "Bot API rate limits apply per chat and globally.",
            ],
            phase=2,
        ),
        ConnectorStatusResponse(
            platform="whatsapp",
            display_name="WhatsApp Cloud API",
            status=(
                ConnectorStatus.LIVE.value
                if whatsapp_configured
                else ConnectorStatus.PENDING_APPROVAL.value
            ),
            status_reason=(
                "Live Phase 3 connector ready (credentials configured in .env)."
                if whatsapp_configured
                else "Connector built (Phase 3). Set WHATSAPP_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID."
            ),
            is_simulator=False,
            is_configured=whatsapp_configured,
            restrictions=[
                "Requires Meta Developer test numbers for sandbox demo.",
                "24-hour customer service window applies to free-form replies.",
                "Webhook requires HTTPS endpoint and X-Hub-Signature-256 verification.",
            ],
            phase=3,
        ),
        ConnectorStatusResponse(
            platform="web",
            display_name="Playwright Web Agent",
            status=ConnectorStatus.LIVE.value,
            status_reason=(
                "Generic semantic web agent ready (Phase 5). "
                "Tested against test-sites/shop-a-spa and test-sites/shop-b-classic."
            ),
            is_simulator=True,
            is_configured=True,
            restrictions=[
                "Zero CAPTCHA, login, or rate-limit bypasses allowed.",
                "Restricted to approved test domains/local demo sites only.",
                "Uses generic ARIA/label/placeholder locators — no site-specific selectors.",
            ],
            phase=5,
        ),
        ConnectorStatusResponse(
            platform="messenger",
            display_name="Meta Messenger",
            status=(
                ConnectorStatus.PENDING_APPROVAL.value
                if messenger_configured
                else ConnectorStatus.RESTRICTED.value
            ),
            status_reason=(
                "Connector built (Phase 7). Token present; awaiting Meta App Review (pages_messaging) for external users."
                if messenger_configured
                else "Restricted: requires Meta App Review (pages_messaging) & Page access token."
            ),
            is_simulator=False,
            is_configured=messenger_configured,
            restrictions=[
                "Requires pages_messaging, pages_manage_metadata, and pages_read_engagement permissions.",
                "24-hour standard messaging window enforced after last user message.",
                "Webhook requires X-Hub-Signature-256 verification.",
            ],
            phase=7,
        ),
        ConnectorStatusResponse(
            platform="instagram",
            display_name="Instagram Messaging API",
            status=(
                ConnectorStatus.PENDING_APPROVAL.value
                if instagram_configured
                else ConnectorStatus.RESTRICTED.value
            ),
            status_reason=(
                "Connector built (Phase 7). Token present; awaiting instagram_manage_messages App Review."
                if instagram_configured
                else "Restricted: requires Professional IG account linked to a Page + Meta App Review."
            ),
            is_simulator=False,
            is_configured=instagram_configured,
            restrictions=[
                "Requires Instagram Business/Creator account linked to a Facebook Page.",
                "Requires instagram_manage_messages and instagram_basic approval.",
                "24-hour standard messaging window applies.",
            ],
            phase=7,
        ),
        ConnectorStatusResponse(
            platform="x",
            display_name="X (Twitter) API v2",
            status=ConnectorStatus.RESTRICTED.value,
            status_reason=(
                "Connector built (Phase 7). DM endpoints require OAuth 2.0 user-context token (dm.read/dm.write) & paid tier."
                if x_configured
                else "Restricted: Free tier cannot access DMs; requires paid tier + OAuth 2.0 user-context token."
            ),
            is_simulator=False,
            is_configured=x_configured,
            restrictions=[
                "No Free tier access to Direct Messages.",
                "App-only Bearer token is rejected for dm_events; OAuth 2.0 user context required.",
                "Tight rate limit (~15 req / 15 min per user) and 30-day rolling DM window.",
            ],
            phase=7,
        ),
    ]
