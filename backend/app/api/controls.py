from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.auth import User, UserRole
from app.models.case import ApprovalStatus, Case, CaseStatus, ControlMode, EngagementApproval
from app.redis_client import (
    get_redis,
    is_global_kill_switch_active,
    set_case_control_mode,
    set_global_kill_switch,
)
from app.schemas import ControlActionRequest, KillSwitchRequest
from app.security.rbac import get_current_user, require_roles
from app.services.audit_service import append_audit_log
from app.services.conversation_service import cancel_queued_replies
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/controls", tags=["controls"])


@router.get("/status")
async def get_control_status(
    current_user: User = Depends(get_current_user),
) -> dict:
    r = await get_redis()
    kill_active = await is_global_kill_switch_active(r)
    return {"global_kill_switch": kill_active}


@router.post("/kill-switch")
async def toggle_global_kill_switch(
    payload: KillSwitchRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.INVESTIGATOR)),
) -> dict:
    r = await get_redis()
    await set_global_kill_switch(r, payload.active)

    action = "GLOBAL_KILL_SWITCH_ENGAGED" if payload.active else "GLOBAL_KILL_SWITCH_RELEASED"
    cancelled_count = 0
    if payload.active:
        res = await db.execute(select(Case).where(Case.status == CaseStatus.ACTIVE.value))
        for case in res.scalars().all():
            case.control_mode = ControlMode.KILLED.value
            case.status = CaseStatus.KILLED.value
            await set_case_control_mode(r, str(case.id), ControlMode.KILLED.value)
        cancelled_count = await cancel_queued_replies(
            db, reason="Cancelled immediately by global kill switch"
        )

    await append_audit_log(
        db,
        action=action,
        entity_type="system_control",
        entity_id="global_kill_switch",
        payload_json={"active": payload.active, "reason": payload.reason},
        actor_id=current_user.id,
        actor_role=current_user.role,
    )
    await db.commit()

    event_payload = {
        "global_kill_switch": payload.active,
        "reason": payload.reason,
        "actor": current_user.email,
    }
    await ws_manager.broadcast("control.kill_switch", event_payload)
    return event_payload


@router.post("/cases/{case_id}/mode")
async def set_case_mode(
    case_id: UUID,
    payload: ControlActionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.INVESTIGATOR)),
) -> dict:
    res = await db.execute(select(Case).where(Case.id == case_id))
    case = res.scalar_one_or_none()
    if case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    # Safety rule: Cannot switch to auto without an approved EngagementApproval
    if payload.mode == ControlMode.AUTO.value:
        r = await get_redis()
        if await is_global_kill_switch_active(r):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Global kill switch is engaged. Release it before resuming auto mode.",
            )
        app_res = await db.execute(
            select(EngagementApproval).where(
                EngagementApproval.case_id == case.id,
                EngagementApproval.status == ApprovalStatus.APPROVED.value,
            )
        )
        if app_res.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Engagement blocked: investigator approval for accounts, objective, and scope is required.",
            )
        case.status = CaseStatus.ACTIVE.value

    if payload.mode == ControlMode.KILLED.value:
        case.status = CaseStatus.KILLED.value
    elif payload.mode == ControlMode.PAUSED.value and case.status == CaseStatus.ACTIVE.value:
        case.status = CaseStatus.PAUSED.value

    case.control_mode = payload.mode
    r = await get_redis()
    await set_case_control_mode(r, str(case.id), payload.mode)

    if payload.mode in (ControlMode.PAUSED.value, ControlMode.KILLED.value, ControlMode.HUMAN_TAKEOVER.value):
        await cancel_queued_replies(
            db, case_id=case.id, reason=f"Cancelled by operator control mode '{payload.mode}'"
        )

    await append_audit_log(
        db,
        action=f"CASE_CONTROL_{payload.mode.upper()}",
        entity_type="case",
        entity_id=str(case.id),
        payload_json={
            "case_number": case.case_number,
            "mode": payload.mode,
            "reason": payload.reason,
        },
        actor_id=current_user.id,
        actor_role=current_user.role,
    )
    await db.commit()

    event_payload = {
        "case_id": str(case.id),
        "case_number": case.case_number,
        "status": case.status,
        "control_mode": case.control_mode,
        "reason": payload.reason,
    }
    await ws_manager.broadcast("control.case_mode", event_payload)
    return event_payload
