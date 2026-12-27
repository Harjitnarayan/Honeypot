from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.audit import AuditLog
from app.models.auth import User, UserRole
from app.schemas import AuditLogResponse, AuditVerifyResponse
from app.security.rbac import require_roles
from app.services.audit_service import verify_audit_chain

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("", response_model=list[AuditLogResponse])
async def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.ADMIN, UserRole.INVESTIGATOR, UserRole.AUDITOR)
    ),
) -> list[AuditLogResponse]:
    res = await db.execute(select(AuditLog).order_by(desc(AuditLog.id)).limit(limit))
    return [AuditLogResponse.model_validate(row) for row in res.scalars().all()]


@router.get("/verify", response_model=AuditVerifyResponse)
async def verify_chain(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.ADMIN, UserRole.INVESTIGATOR, UserRole.AUDITOR)
    ),
) -> AuditVerifyResponse:
    result = await verify_audit_chain(db)
    return AuditVerifyResponse(**result)
