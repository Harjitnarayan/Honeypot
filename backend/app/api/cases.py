from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.auth import User, UserRole
from app.models.case import ApprovalStatus, Case, CaseStatus, ControlMode, EngagementApproval
from app.redis_client import get_redis, set_case_control_mode
from app.schemas import (
    ApprovalCreate,
    ApprovalDecision,
    ApprovalResponse,
    CaseCreate,
    CaseResponse,
)
from app.security.rbac import get_current_user, require_roles
from app.services.audit_service import append_audit_log
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/cases", tags=["cases"])


async def _generate_case_number(db: AsyncSession) -> str:
    year = datetime.now(timezone.utc).year
    res = await db.execute(select(func.count(Case.id)))
    count = res.scalar_one() or 0
    return f"TN-HP-{year}-{count + 1:04d}"


@router.get("", response_model=list[CaseResponse])
async def list_cases(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[CaseResponse]:
    res = await db.execute(
        select(Case)
        .options(selectinload(Case.approvals))
        .order_by(desc(Case.created_at))
    )
    cases = res.scalars().all()
    return [CaseResponse.model_validate(c) for c in cases]


@router.post("", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
async def create_case(
    payload: CaseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.INVESTIGATOR)),
) -> CaseResponse:
    case_number = await _generate_case_number(db)
    new_case = Case(
        case_number=case_number,
        title=payload.title.strip(),
        description=payload.description.strip(),
        fraud_category=payload.fraud_category.strip(),
        status=CaseStatus.DRAFT.value,
        control_mode=ControlMode.PAUSED.value,
        created_by=current_user.id,
    )
    db.add(new_case)
    await db.flush()

    await append_audit_log(
        db,
        action="CASE_CREATED",
        entity_type="case",
        entity_id=str(new_case.id),
        payload_json={
            "case_number": case_number,
            "title": new_case.title,
            "fraud_category": new_case.fraud_category,
        },
        actor_id=current_user.id,
        actor_role=current_user.role,
    )
    await db.commit()

    res = await db.execute(
        select(Case).options(selectinload(Case.approvals)).where(Case.id == new_case.id)
    )
    loaded = res.scalar_one()
    dto = CaseResponse.model_validate(loaded)
    await ws_manager.broadcast("case.created", dto.model_dump(mode="json"))
    return dto


@router.get("/{case_id}", response_model=CaseResponse)
async def get_case(
    case_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CaseResponse:
    res = await db.execute(
        select(Case).options(selectinload(Case.approvals)).where(Case.id == case_id)
    )
    case = res.scalar_one_or_none()
    if case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    return CaseResponse.model_validate(case)


@router.post(
    "/{case_id}/approvals",
    response_model=ApprovalResponse,
    status_code=status.HTTP_201_CREATED,
)
async def request_approval(
    case_id: UUID,
    payload: ApprovalCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.INVESTIGATOR)),
) -> ApprovalResponse:
    res = await db.execute(select(Case).where(Case.id == case_id))
    case = res.scalar_one_or_none()
    if case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    if case.status == CaseStatus.KILLED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot request approval for a killed case",
        )

    approval = EngagementApproval(
        case_id=case.id,
        objective=payload.objective.strip(),
        scope_summary=payload.scope_summary.strip(),
        approved_account_ids=payload.approved_account_ids,
        approved_target_identifiers=payload.approved_target_identifiers,
        status=ApprovalStatus.PENDING.value,
        requested_by=current_user.id,
    )
    db.add(approval)
    case.status = CaseStatus.PENDING_APPROVAL.value
    await db.flush()

    await append_audit_log(
        db,
        action="APPROVAL_REQUESTED",
        entity_type="engagement_approval",
        entity_id=str(approval.id),
        payload_json={
            "case_id": str(case.id),
            "case_number": case.case_number,
            "approved_account_ids": payload.approved_account_ids,
            "approved_target_identifiers": payload.approved_target_identifiers,
        },
        actor_id=current_user.id,
        actor_role=current_user.role,
    )
    await db.commit()
    await db.refresh(approval)

    dto = ApprovalResponse.model_validate(approval)
    await ws_manager.broadcast("approval.requested", dto.model_dump(mode="json"))
    return dto


@router.post("/{case_id}/approvals/{approval_id}/decide", response_model=ApprovalResponse)
async def decide_approval(
    case_id: UUID,
    approval_id: UUID,
    payload: ApprovalDecision,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.INVESTIGATOR)),
) -> ApprovalResponse:
    res = await db.execute(
        select(EngagementApproval).where(
            EngagementApproval.id == approval_id,
            EngagementApproval.case_id == case_id,
        )
    )
    approval = res.scalar_one_or_none()
    if approval is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval not found")

    case_res = await db.execute(select(Case).where(Case.id == case_id))
    case = case_res.scalar_one()

    approval.status = payload.decision
    approval.decision_notes = payload.decision_notes.strip()
    approval.decided_by = current_user.id
    approval.decided_at = datetime.now(timezone.utc)

    redis_mode = ControlMode.PAUSED.value
    if payload.decision == ApprovalStatus.APPROVED.value:
        case.status = CaseStatus.ACTIVE.value
        case.control_mode = ControlMode.PAUSED.value  # Start paused until operator explicitly enables auto
    elif payload.decision in (ApprovalStatus.REJECTED.value, ApprovalStatus.REVOKED.value):
        case.status = CaseStatus.PAUSED.value
        case.control_mode = ControlMode.PAUSED.value

    await append_audit_log(
        db,
        action=f"APPROVAL_{payload.decision.upper()}",
        entity_type="engagement_approval",
        entity_id=str(approval.id),
        payload_json={
            "case_id": str(case.id),
            "case_number": case.case_number,
            "decision": payload.decision,
            "notes": approval.decision_notes,
        },
        actor_id=current_user.id,
        actor_role=current_user.role,
    )
    await db.commit()
    await db.refresh(approval)

    try:
        r = await get_redis()
        await set_case_control_mode(r, str(case.id), redis_mode)
    except Exception:
        pass

    dto = ApprovalResponse.model_validate(approval)
    await ws_manager.broadcast("approval.decided", dto.model_dump(mode="json"))
    return dto


@router.get("/approvals/pending", response_model=list[ApprovalResponse])
async def list_pending_approvals(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ApprovalResponse]:
    res = await db.execute(
        select(EngagementApproval)
        .where(EngagementApproval.status == ApprovalStatus.PENDING.value)
        .order_by(desc(EngagementApproval.created_at))
    )
    return [ApprovalResponse.model_validate(a) for a in res.scalars().all()]
