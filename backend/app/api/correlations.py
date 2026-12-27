from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.correlation import run_correlation_scan
from app.agents.extraction import build_extraction_graph
from app.database import get_db
from app.llm.factory import get_llm_provider
from app.models.auth import User, UserRole
from app.models.correlation import AccountLinkCandidate, CorrelationMatch, Indicator
from app.models.evidence import Conversation, EvidenceMessage
from app.security.rbac import get_current_user, require_roles
from app.services.audit_service import append_audit_log
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/correlations", tags=["correlations"])


class LinkDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    review_notes: str = Field(default="")


@router.get("/indicators")
async def list_indicators(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    res = await db.execute(select(Indicator).order_by(desc(Indicator.created_at)))
    return [
        {
            "id": str(i.id),
            "case_id": str(i.case_id),
            "conversation_id": str(i.conversation_id),
            "evidence_message_id": str(i.evidence_message_id),
            "indicator_type": i.indicator_type,
            "raw_value": i.raw_value,
            "normalized_value": i.normalized_value,
            "evidence_tag": i.evidence_tag,
            "extraction_method": i.extraction_method,
            "is_valid_format": i.is_valid_format,
            "confidence": i.confidence,
            "created_at": i.created_at,
        }
        for i in res.scalars().all()
    ]


@router.post("/extract/{conversation_id}")
async def extract_from_conversation(
    conversation_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.INVESTIGATOR, UserRole.ANALYST)),
) -> dict:
    conv_res = await db.execute(select(Conversation).where(Conversation.id == conversation_id))
    conv = conv_res.scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    msgs_res = await db.execute(
        select(EvidenceMessage).where(EvidenceMessage.conversation_id == conversation_id)
    )
    try:
        llm = get_llm_provider()
    except Exception:
        llm = None

    graph = build_extraction_graph(llm)
    added = 0
    for msg in msgs_res.scalars().all():
        out = await graph.ainvoke(
            {
                "message_text": msg.body_text,
                "sender_role": msg.sender_role,
                "regex_items": [],
                "llm_items": [],
                "merged_items": [],
            }
        )
        for item in out["merged_items"]:
            exists_res = await db.execute(
                select(Indicator).where(
                    Indicator.evidence_message_id == msg.id,
                    Indicator.indicator_type == item.indicator_type,
                    Indicator.normalized_value == item.normalized_value,
                )
            )
            if exists_res.scalar_one_or_none() is None:
                db.add(
                    Indicator(
                        case_id=conv.case_id,
                        conversation_id=conv.id,
                        evidence_message_id=msg.id,
                        indicator_type=item.indicator_type,
                        raw_value=item.raw_value,
                        normalized_value=item.normalized_value,
                        evidence_tag=item.evidence_tag,
                        extraction_method=item.extraction_method,
                        is_valid_format=item.is_valid_format,
                        confidence=item.confidence,
                    )
                )
                added += 1
    await db.commit()
    return {"conversation_id": str(conversation_id), "indicators_added": added}


@router.post("/scan")
async def trigger_correlation_scan(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.INVESTIGATOR, UserRole.ANALYST)),
) -> dict:
    return await run_correlation_scan(db)


@router.get("/matches")
async def list_matches(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    res = await db.execute(select(CorrelationMatch).order_by(desc(CorrelationMatch.created_at)))
    return [
        {
            "id": str(m.id),
            "indicator_a_id": str(m.indicator_a_id),
            "indicator_b_id": str(m.indicator_b_id),
            "indicator_type": m.indicator_type,
            "match_type": m.match_type,
            "similarity_score": m.similarity_score,
            "cross_case": m.cross_case,
            "cross_platform": m.cross_platform,
            "rationale": m.rationale,
            "created_at": m.created_at,
        }
        for m in res.scalars().all()
    ]


@router.get("/links")
async def list_link_candidates(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    res = await db.execute(select(AccountLinkCandidate).order_by(desc(AccountLinkCandidate.created_at)))
    return [
        {
            "id": str(c.id),
            "conversation_a_id": str(c.conversation_a_id),
            "conversation_b_id": str(c.conversation_b_id),
            "match_basis": c.match_basis,
            "status": c.status,
            "reviewed_by": str(c.reviewed_by) if c.reviewed_by else None,
            "review_notes": c.review_notes,
            "reviewed_at": c.reviewed_at,
            "created_at": c.created_at,
        }
        for c in res.scalars().all()
    ]


@router.post("/links/{link_id}/decide")
async def decide_link_candidate(
    link_id: UUID,
    payload: LinkDecisionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.INVESTIGATOR)),
) -> dict:
    res = await db.execute(
        select(AccountLinkCandidate).where(AccountLinkCandidate.id == link_id)
    )
    cand = res.scalar_one_or_none()
    if cand is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Link candidate not found")

    cand.status = payload.decision
    cand.review_notes = payload.review_notes.strip()
    cand.reviewed_by = current_user.id
    cand.reviewed_at = datetime.now(timezone.utc)

    await append_audit_log(
        db,
        action=f"ACCOUNT_LINK_{payload.decision.upper()}",
        entity_type="account_link_candidate",
        entity_id=str(cand.id),
        payload_json={
            "conversation_a_id": str(cand.conversation_a_id),
            "conversation_b_id": str(cand.conversation_b_id),
            "decision": payload.decision,
            "notes": cand.review_notes,
        },
        actor_id=current_user.id,
        actor_role=current_user.role,
    )
    await db.commit()
    await ws_manager.broadcast(
        "correlation.link_decided",
        {"link_id": str(cand.id), "status": cand.status},
    )
    return {"id": str(cand.id), "status": cand.status, "review_notes": cand.review_notes}
