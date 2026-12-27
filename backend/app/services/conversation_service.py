from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.conversation import build_conversation_graph
from app.config import get_settings
from app.connectors.base import BaseConnector, NormalizedMessage
from app.llm.base import LLMProvider
from app.models.ai import AgentRun, OutboundQueueItem, PolicyGateLog
from app.models.case import Case, ControlMode
from app.models.connector import PlatformAccount
from app.models.evidence import Conversation, EvidenceMessage
from app.safety.approval_guard import check_engagement_allowed
from app.safety.policy_gate import evaluate_outbound_policy
from app.security.hashing import canonical_json, sha256_text
from app.services.audit_service import append_audit_log
from app.services.ws_manager import ws_manager


def _compute_message_hash(msg: NormalizedMessage) -> str:
    return sha256_text(
        canonical_json(
            {
                "external_thread_id": msg.external_thread_id,
                "platform_message_id": msg.platform_message_id,
                "direction": msg.direction,
                "sender_external_id": msg.sender_external_id,
                "body_text": msg.body_text,
                "timestamp": msg.timestamp.astimezone(timezone.utc).isoformat(),
            }
        )
    )


async def cancel_queued_replies(
    db: AsyncSession,
    *,
    case_id: Optional[UUID] = None,
    reason: str = "Cancelled by operator safety control",
) -> int:
    """Instantly cancel all queued outbound replies for a case or globally."""
    stmt = (
        update(OutboundQueueItem)
        .where(OutboundQueueItem.status == "queued")
        .values(
            status="cancelled_by_control",
            error_reason=reason,
            processed_at=datetime.now(timezone.utc),
        )
    )
    if case_id is not None:
        stmt = stmt.where(OutboundQueueItem.case_id == case_id)
    res = await db.execute(stmt)
    return int(res.rowcount or 0)


async def get_or_create_conversation(
    db: AsyncSession,
    *,
    case_id: UUID,
    account: PlatformAccount,
    normalized: NormalizedMessage,
) -> Conversation:
    res = await db.execute(
        select(Conversation).where(
            Conversation.case_id == case_id,
            Conversation.platform == account.platform,
            Conversation.external_thread_id == normalized.external_thread_id,
        )
    )
    conv = res.scalar_one_or_none()
    if conv is None:
        conv = Conversation(
            case_id=case_id,
            platform_account_id=account.id,
            platform=account.platform,
            external_thread_id=normalized.external_thread_id,
            target_identifier=normalized.sender_external_id,
            target_display_name=normalized.sender_external_id,
            control_mode=ControlMode.AUTO.value,
            status="active",
            last_message_at=normalized.timestamp,
        )
        db.add(conv)
        await db.flush()
    else:
        conv.last_message_at = normalized.timestamp
    return conv


async def append_evidence_message(
    db: AsyncSession,
    *,
    conversation_id: UUID,
    normalized: NormalizedMessage,
    sender_role: str,
) -> EvidenceMessage:
    record = EvidenceMessage(
        conversation_id=conversation_id,
        platform_message_id=normalized.platform_message_id or None,
        direction=normalized.direction,
        sender_role=sender_role,
        sender_external_id=normalized.sender_external_id,
        body_text=normalized.body_text,
        raw_payload_json=normalized.raw_payload,
        message_sha256=_compute_message_hash(normalized),
        received_or_sent_at=normalized.timestamp,
    )
    db.add(record)
    await db.flush()
    return record


async def enqueue_and_dispatch_reply(
    db: AsyncSession,
    redis_client,
    *,
    case_id: UUID,
    conversation: Conversation,
    account_identifier: str,
    draft_text: str,
    source: str,  # agent | human_investigator
    connector: Optional[BaseConnector],
    actor_id: Optional[UUID] = None,
    actor_role: str = "agent",
    allow_human_override: bool = False,
) -> OutboundQueueItem:
    """
    Create outbound_queue entry, enforce kill switch/approval guard + deterministic Policy Gate,
    log decision, and call connector.send() ONLY if allowed.
    """
    item = OutboundQueueItem(
        case_id=case_id,
        conversation_id=conversation.id,
        source=source,
        draft_text=draft_text,
        target_identifier=conversation.target_identifier,
        status="queued",
    )
    db.add(item)
    await db.flush()

    # Check 1: Engagement guard (kill switch, mode, approval scope)
    guard = await check_engagement_allowed(
        db,
        redis_client,
        case_id=case_id,
        account_identifier=account_identifier,
        target_identifier=conversation.target_identifier,
        require_auto_mode=not allow_human_override,
    )
    if not guard.allowed:
        item.status = "cancelled_by_control"
        item.error_reason = guard.reason
        item.processed_at = datetime.now(timezone.utc)
        await append_audit_log(
            db,
            action="OUTBOUND_CANCELLED_BY_CONTROL",
            entity_type="outbound_queue",
            entity_id=str(item.id),
            payload_json={"reason": guard.reason, "source": source},
            actor_id=actor_id,
            actor_role=actor_role,
        )
        await db.commit()
        return item

    # Check 2: Deterministic Policy Gate
    approved_targets = list(guard.approval.approved_target_identifiers or []) if guard.approval else []
    decision = evaluate_outbound_policy(
        draft_text=draft_text,
        target_identifier=conversation.target_identifier,
        approved_target_identifiers=approved_targets,
    )
    gate_log = PolicyGateLog(
        outbound_queue_id=item.id,
        decision=decision.decision,
        triggered_rules=decision.triggered_rules,
        explanation=decision.explanation,
    )
    db.add(gate_log)
    await db.flush()

    if not decision.allowed:
        item.status = "policy_blocked"
        item.error_reason = decision.explanation
        item.processed_at = datetime.now(timezone.utc)
        await append_audit_log(
            db,
            action="POLICY_GATE_BLOCK",
            entity_type="outbound_queue",
            entity_id=str(item.id),
            payload_json={
                "rules": decision.triggered_rules,
                "explanation": decision.explanation,
                "source": source,
            },
            actor_id=actor_id,
            actor_role=actor_role,
        )
        await db.commit()
        await ws_manager.broadcast(
            "policy.blocked",
            {"queue_id": str(item.id), "rules": decision.triggered_rules},
        )
        return item

    # Check 3: Send immediately via BaseConnector (if configured/provided)
    if connector is None:
        item.status = "failed"
        item.error_reason = "No live connector instance available."
        item.processed_at = datetime.now(timezone.utc)
        await db.commit()
        return item

    # Final pre-send kill-switch check right before external network call
    final_guard = await check_engagement_allowed(
        db,
        redis_client,
        case_id=case_id,
        account_identifier=account_identifier,
        target_identifier=conversation.target_identifier,
        require_auto_mode=not allow_human_override,
    )
    if not final_guard.allowed:
        item.status = "cancelled_by_control"
        item.error_reason = final_guard.reason
        item.processed_at = datetime.now(timezone.utc)
        await db.commit()
        return item

    sent_msg = await connector.send(conversation.external_thread_id, draft_text)
    ev_msg = await append_evidence_message(
        db,
        conversation_id=conversation.id,
        normalized=sent_msg,
        sender_role="agent" if source == "agent" else "human_investigator",
    )
    conversation.last_message_at = sent_msg.timestamp
    item.status = "sent"
    item.evidence_message_id = ev_msg.id
    item.processed_at = datetime.now(timezone.utc)

    await append_audit_log(
        db,
        action="OUTBOUND_SENT",
        entity_type="outbound_queue",
        entity_id=str(item.id),
        payload_json={
            "conversation_id": str(conversation.id),
            "evidence_message_id": str(ev_msg.id),
            "source": source,
        },
        actor_id=actor_id,
        actor_role=actor_role,
    )
    await db.commit()
    await ws_manager.broadcast(
        "message.outbound",
        {"conversation_id": str(conversation.id), "message_id": str(ev_msg.id)},
    )
    return item


async def handle_inbound_message(
    db: AsyncSession,
    redis_client,
    *,
    case_id: UUID,
    account: PlatformAccount,
    normalized: NormalizedMessage,
    llm: Optional[LLMProvider],
    connector: Optional[BaseConnector],
) -> dict:
    """
    Full Phase 2 inbound pipeline:
    1. Append raw inbound message to evidence_messages (never modified)
    2. Check engagement guard / kill switch / control mode
    3. Invoke LangGraph Conversation Agent with untrusted-input wrapping
    4. Record AI output separately in agent_runs
    5. Escalate if unsure/injection detected, else queue + Policy Gate + send
    """
    conv = await get_or_create_conversation(
        db, case_id=case_id, account=account, normalized=normalized
    )
    ev_in = await append_evidence_message(
        db, conversation_id=conv.id, normalized=normalized, sender_role="suspect"
    )
    await append_audit_log(
        db,
        action="INBOUND_EVIDENCE_STORED",
        entity_type="evidence_message",
        entity_id=str(ev_in.id),
        payload_json={
            "conversation_id": str(conv.id),
            "platform": account.platform,
            "message_sha256": ev_in.message_sha256,
        },
        actor_role="system",
    )
    await db.commit()
    await ws_manager.broadcast(
        "message.inbound",
        {"conversation_id": str(conv.id), "message_id": str(ev_in.id)},
    )

    guard = await check_engagement_allowed(
        db,
        redis_client,
        case_id=case_id,
        account_identifier=account.external_account_id or account.label,
        target_identifier=conv.target_identifier,
        require_auto_mode=True,
    )
    if not guard.allowed or llm is None:
        return {
            "conversation_id": str(conv.id),
            "evidence_message_id": str(ev_in.id),
            "agent_invoked": False,
            "reason": guard.reason if not guard.allowed else "LLM provider not configured.",
        }

    # Build history from append-only evidence table
    hist_res = await db.execute(
        select(EvidenceMessage)
        .where(EvidenceMessage.conversation_id == conv.id)
        .order_by(EvidenceMessage.received_or_sent_at.asc())
    )
    hist_rows = hist_res.scalars().all()
    history_dicts = [
        {"role": row.sender_role, "text": row.body_text}
        for row in hist_rows[:-1]
    ]

    settings = get_settings()
    graph = build_conversation_graph(llm)
    state_out = await graph.ainvoke(
        {
            "objective": guard.approval.objective if guard.approval else "",
            "scope_summary": guard.approval.scope_summary if guard.approval else "",
            "history": history_dicts,
            "latest_message": normalized.body_text,
            "escalation_threshold": settings.agent_escalation_threshold,
            "injection_signals": [],
            "reply_text": "",
            "confidence": 0.0,
            "intent_summary": "",
            "escalated": False,
            "escalation_reason": "",
            "latency_ms": 0,
        }
    )

    run = AgentRun(
        conversation_id=conv.id,
        agent_type="conversation",
        llm_provider=llm.provider_name,
        llm_model=llm.model_name,
        input_message_ids=[str(ev_in.id)],
        output_json={
            "reply_text": state_out["reply_text"],
            "intent_summary": state_out["intent_summary"],
            "injection_signals": state_out["injection_signals"],
        },
        confidence=state_out["confidence"],
        escalated=state_out["escalated"],
        escalation_reason=state_out["escalation_reason"] or None,
        latency_ms=state_out["latency_ms"],
    )
    db.add(run)
    await db.flush()

    if state_out["escalated"]:
        conv.status = "escalated"
        await append_audit_log(
            db,
            action="AGENT_ESCALATED",
            entity_type="agent_run",
            entity_id=str(run.id),
            payload_json={"reason": state_out["escalation_reason"]},
            actor_role="agent",
        )
        await db.commit()
        return {
            "conversation_id": str(conv.id),
            "evidence_message_id": str(ev_in.id),
            "agent_invoked": True,
            "escalated": True,
            "escalation_reason": state_out["escalation_reason"],
        }

    queued = await enqueue_and_dispatch_reply(
        db,
        redis_client,
        case_id=case_id,
        conversation=conv,
        account_identifier=account.external_account_id or account.label,
        draft_text=state_out["reply_text"],
        source="agent",
        connector=connector,
        actor_role="agent",
        allow_human_override=False,
    )
    return {
        "conversation_id": str(conv.id),
        "evidence_message_id": str(ev_in.id),
        "agent_invoked": True,
        "escalated": False,
        "outbound_queue_id": str(queued.id),
        "outbound_status": queued.status,
    }
