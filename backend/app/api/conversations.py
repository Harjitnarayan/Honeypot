from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.connectors.telegram import TelegramConnector
from app.connectors.whatsapp import WhatsAppConnector
from app.database import get_db
from app.models.ai import AgentRun, OutboundQueueItem, PolicyGateLog
from app.models.auth import User, UserRole
from app.models.connector import PlatformAccount
from app.models.evidence import Conversation, EvidenceMessage
from app.redis_client import get_redis
from app.security.rbac import get_current_user, require_roles
from app.services.conversation_service import enqueue_and_dispatch_reply

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


class HumanSendRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4096)


@router.get("")
async def list_conversations(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    res = await db.execute(select(Conversation).order_by(desc(Conversation.last_message_at)))
    rows = res.scalars().all()
    return [
        {
            "id": str(c.id),
            "case_id": str(c.case_id),
            "platform": c.platform,
            "external_thread_id": c.external_thread_id,
            "target_identifier": c.target_identifier,
            "target_display_name": c.target_display_name,
            "control_mode": c.control_mode,
            "status": c.status,
            "started_at": c.started_at,
            "last_message_at": c.last_message_at,
        }
        for c in rows
    ]


@router.get("/{conversation_id}")
async def get_conversation_detail(
    conversation_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    conv_res = await db.execute(select(Conversation).where(Conversation.id == conversation_id))
    conv = conv_res.scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    msgs_res = await db.execute(
        select(EvidenceMessage)
        .where(EvidenceMessage.conversation_id == conversation_id)
        .order_by(EvidenceMessage.received_or_sent_at.asc())
    )
    runs_res = await db.execute(
        select(AgentRun)
        .where(AgentRun.conversation_id == conversation_id)
        .order_by(desc(AgentRun.created_at))
    )
    queue_res = await db.execute(
        select(OutboundQueueItem)
        .where(OutboundQueueItem.conversation_id == conversation_id)
        .order_by(desc(OutboundQueueItem.created_at))
    )
    queue_items = queue_res.scalars().all()
    queue_ids = [q.id for q in queue_items]
    gate_logs: dict[str, dict] = {}
    if queue_ids:
        logs_res = await db.execute(
            select(PolicyGateLog).where(PolicyGateLog.outbound_queue_id.in_(queue_ids))
        )
        for gl in logs_res.scalars().all():
            gate_logs[str(gl.outbound_queue_id)] = {
                "decision": gl.decision,
                "triggered_rules": gl.triggered_rules,
                "explanation": gl.explanation,
                "checked_at": gl.checked_at,
            }

    return {
        "conversation": {
            "id": str(conv.id),
            "case_id": str(conv.case_id),
            "platform": conv.platform,
            "external_thread_id": conv.external_thread_id,
            "target_identifier": conv.target_identifier,
            "control_mode": conv.control_mode,
            "status": conv.status,
        },
        "messages": [
            {
                "id": str(m.id),
                "direction": m.direction,
                "sender_role": m.sender_role,
                "sender_external_id": m.sender_external_id,
                "body_text": m.body_text,
                "message_sha256": m.message_sha256,
                "received_or_sent_at": m.received_or_sent_at,
            }
            for m in msgs_res.scalars().all()
        ],
        "agent_runs": [
            {
                "id": str(a.id),
                "llm_provider": a.llm_provider,
                "llm_model": a.llm_model,
                "confidence": a.confidence,
                "escalated": a.escalated,
                "escalation_reason": a.escalation_reason,
                "output_json": a.output_json,
                "latency_ms": a.latency_ms,
                "created_at": a.created_at,
            }
            for a in runs_res.scalars().all()
        ],
        "outbound_queue": [
            {
                "id": str(q.id),
                "source": q.source,
                "draft_text": q.draft_text,
                "status": q.status,
                "error_reason": q.error_reason,
                "policy_gate": gate_logs.get(str(q.id)),
                "created_at": q.created_at,
                "processed_at": q.processed_at,
            }
            for q in queue_items
        ],
    }


@router.post("/{conversation_id}/send")
async def human_send_message(
    conversation_id: UUID,
    payload: HumanSendRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.INVESTIGATOR)),
) -> dict:
    conv_res = await db.execute(select(Conversation).where(Conversation.id == conversation_id))
    conv = conv_res.scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    acct_res = await db.execute(
        select(PlatformAccount).where(PlatformAccount.id == conv.platform_account_id)
    )
    account = acct_res.scalar_one()

    settings = get_settings()
    if conv.platform == "telegram":
        connector = TelegramConnector(bot_token=settings.telegram_bot_token)
    elif conv.platform == "whatsapp":
        connector = WhatsAppConnector(
            access_token=settings.whatsapp_access_token,
            phone_number_id=settings.whatsapp_phone_number_id,
            api_version=settings.whatsapp_api_version,
        )
    else:
        connector = None
    r = await get_redis()
    item = await enqueue_and_dispatch_reply(
        db,
        r,
        case_id=conv.case_id,
        conversation=conv,
        account_identifier=account.external_account_id or account.label,
        draft_text=payload.text,
        source="human_investigator",
        connector=connector,
        actor_id=current_user.id,
        actor_role=current_user.role,
        allow_human_override=True,
    )
    return {
        "queue_id": str(item.id),
        "status": item.status,
        "error_reason": item.error_reason,
    }


@router.post("/queue/{queue_id}/cancel")
async def cancel_single_queued_item(
    queue_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.INVESTIGATOR)),
) -> dict:
    res = await db.execute(select(OutboundQueueItem).where(OutboundQueueItem.id == queue_id))
    item = res.scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Queue item not found")
    if item.status != "queued":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Item is already '{item.status}'")

    item.status = "cancelled_by_control"
    item.error_reason = f"Cancelled manually by {current_user.email}"
    item.processed_at = datetime.now(timezone.utc)
    await db.commit()
    return {"queue_id": str(item.id), "status": item.status}
