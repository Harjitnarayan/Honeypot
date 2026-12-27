import json
from typing import Any, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.connectors.telegram import TelegramConnector, verify_telegram_webhook_secret
from app.connectors.whatsapp import WhatsAppConnector, verify_meta_webhook_signature
from app.database import get_db
from app.llm.factory import get_llm_provider
from app.models.connector import PlatformAccount
from app.redis_client import get_redis
from app.services.conversation_service import handle_inbound_message

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


@router.post("/telegram")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    if settings.telegram_webhook_secret and not verify_telegram_webhook_secret(
        x_telegram_bot_api_secret_token, settings.telegram_webhook_secret
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid Telegram webhook secret token.",
        )

    update_payload = await request.json()
    connector = TelegramConnector(
        bot_token=settings.telegram_bot_token,
        webhook_secret=settings.telegram_webhook_secret,
    )
    messages = await connector.receive(update_payload)
    if not messages:
        return {"ok": True, "processed": 0}

    acct_res = await db.execute(
        select(PlatformAccount).where(PlatformAccount.platform == "telegram").limit(1)
    )
    account = acct_res.scalar_one_or_none()
    if account is None or account.case_id is None:
        return {"ok": True, "processed": 0, "reason": "No Telegram account bound to an active case."}

    r = await get_redis()
    try:
        llm = get_llm_provider()
    except Exception:
        llm = None

    results = []
    for msg in messages:
        out = await handle_inbound_message(
            db,
            r,
            case_id=account.case_id,
            account=account,
            normalized=msg,
            llm=llm,
            connector=connector,
        )
        results.append(out)
    return {"ok": True, "processed": len(results), "results": results}


@router.get("/whatsapp", response_class=PlainTextResponse)
async def whatsapp_webhook_verify(
    hub_mode: Optional[str] = Query(default=None, alias="hub.mode"),
    hub_challenge: Optional[str] = Query(default=None, alias="hub.challenge"),
    hub_verify_token: Optional[str] = Query(default=None, alias="hub.verify_token"),
) -> PlainTextResponse:
    settings = get_settings()
    if (
        hub_mode == "subscribe"
        and settings.whatsapp_verify_token
        and hub_verify_token == settings.whatsapp_verify_token
        and hub_challenge is not None
    ):
        return PlainTextResponse(content=hub_challenge, status_code=200)
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="WhatsApp webhook verification failed.",
    )


@router.post("/whatsapp")
async def whatsapp_webhook(
    request: Request,
    x_hub_signature_256: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    raw_body = await request.body()

    if settings.whatsapp_app_secret and not verify_meta_webhook_signature(
        raw_body, x_hub_signature_256, settings.whatsapp_app_secret
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-Hub-Signature-256 signature.",
        )

    payload = json.loads(raw_body.decode("utf-8"))
    connector = WhatsAppConnector(
        access_token=settings.whatsapp_access_token,
        phone_number_id=settings.whatsapp_phone_number_id,
        api_version=settings.whatsapp_api_version,
    )
    messages = await connector.receive(payload)
    if not messages:
        return {"ok": True, "processed": 0}

    acct_res = await db.execute(
        select(PlatformAccount).where(PlatformAccount.platform == "whatsapp").limit(1)
    )
    account = acct_res.scalar_one_or_none()
    if account is None or account.case_id is None:
        return {"ok": True, "processed": 0, "reason": "No WhatsApp account bound to an active case."}

    r = await get_redis()
    try:
        llm = get_llm_provider()
    except Exception:
        llm = None

    results = []
    for msg in messages:
        out = await handle_inbound_message(
            db,
            r,
            case_id=account.case_id,
            account=account,
            normalized=msg,
            llm=llm,
            connector=connector,
        )
        results.append(out)
    return {"ok": True, "processed": len(results), "results": results}
