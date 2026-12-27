from dataclasses import dataclass
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.case import ApprovalStatus, Case, CaseStatus, ControlMode, EngagementApproval
from app.redis_client import get_case_control_mode, is_global_kill_switch_active


@dataclass
class GuardResult:
    allowed: bool
    reason: str
    approval: Optional[EngagementApproval] = None


async def check_engagement_allowed(
    db: AsyncSession,
    redis_client,
    case_id: UUID,
    account_identifier: str,
    target_identifier: str,
    require_auto_mode: bool = True,
) -> GuardResult:
    """
    Enforces code-level safety rules before LLM invocation or outbound send:
    1. Global kill switch must be OFF
    2. Case must not be killed/paused (unless human_takeover manual send)
    3. Case must have an APPROVED EngagementApproval covering account + target
    """
    if await is_global_kill_switch_active(redis_client):
        return GuardResult(False, "Global kill switch is engaged.")

    case_res = await db.execute(select(Case).where(Case.id == case_id))
    case = case_res.scalar_one_or_none()
    if case is None:
        return GuardResult(False, "Case not found.")
    if case.status == CaseStatus.KILLED.value or case.control_mode == ControlMode.KILLED.value:
        return GuardResult(False, "Case has been killed.")

    redis_mode = await get_case_control_mode(redis_client, str(case_id))
    effective_mode = redis_mode or case.control_mode
    if effective_mode == ControlMode.KILLED.value:
        return GuardResult(False, "Case kill flag is active in Redis.")
    if require_auto_mode and effective_mode != ControlMode.AUTO.value:
        return GuardResult(False, f"Case control mode is '{effective_mode}', not 'auto'.")

    app_res = await db.execute(
        select(EngagementApproval)
        .where(
            EngagementApproval.case_id == case_id,
            EngagementApproval.status == ApprovalStatus.APPROVED.value,
        )
        .order_by(EngagementApproval.decided_at.desc())
    )
    approval = app_res.scalars().first()
    if approval is None:
        return GuardResult(False, "No approved EngagementApproval exists for this case.")

    approved_accounts = {str(a).strip().lower() for a in (approval.approved_account_ids or [])}
    if account_identifier.strip().lower() not in approved_accounts:
        return GuardResult(
            False,
            f"Account '{account_identifier}' is not in the approved engagement accounts.",
        )

    approved_targets = {
        str(t).strip().lower() for t in (approval.approved_target_identifiers or []) if str(t).strip()
    }
    if approved_targets and target_identifier.strip().lower() not in approved_targets:
        return GuardResult(
            False,
            f"Target '{target_identifier}' is not in the approved target identifier list.",
        )

    return GuardResult(True, "Engagement approved and active.", approval=approval)
