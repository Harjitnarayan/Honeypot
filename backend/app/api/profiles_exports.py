from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.profiling import generate_suspect_profile
from app.database import get_db
from app.llm.factory import get_llm_provider
from app.models.audit import ExportRecord
from app.models.auth import User, UserRole
from app.models.correlation import SuspectProfile
from app.security.rbac import get_current_user, require_roles
from app.services.audit_service import append_audit_log
from app.services.export_service import create_hashed_export

profiles_router = APIRouter(prefix="/api/profiles", tags=["profiles"])
exports_router = APIRouter(prefix="/api/exports", tags=["exports"])


@profiles_router.get("")
async def list_profiles(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    res = await db.execute(select(SuspectProfile).order_by(desc(SuspectProfile.created_at)))
    return [
        {
            "id": str(p.id),
            "case_id": str(p.case_id),
            "profile_label": p.profile_label,
            "fraud_category": p.fraud_category,
            "summary": p.summary,
            "evidence_refs": p.evidence_refs,
            "contradictions": p.contradictions,
            "open_questions": p.open_questions,
            "approved_conversation_ids": p.approved_conversation_ids,
            "generation_mode": p.generation_mode,
            "created_at": p.created_at,
        }
        for p in res.scalars().all()
    ]


@profiles_router.post("/{case_id}/generate", status_code=status.HTTP_201_CREATED)
async def create_profile(
    case_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.INVESTIGATOR, UserRole.ANALYST)),
) -> dict:
    try:
        llm = get_llm_provider()
    except Exception:
        llm = None

    profile = await generate_suspect_profile(db, case_id=case_id, llm=llm)
    await append_audit_log(
        db,
        action="PROFILE_GENERATED",
        entity_type="suspect_profile",
        entity_id=str(profile.id),
        payload_json={"case_id": str(case_id), "generation_mode": profile.generation_mode},
        actor_id=current_user.id,
        actor_role=current_user.role,
    )
    await db.commit()
    return {
        "id": str(profile.id),
        "case_id": str(profile.case_id),
        "profile_label": profile.profile_label,
        "fraud_category": profile.fraud_category,
        "summary": profile.summary,
        "evidence_refs": profile.evidence_refs,
        "contradictions": profile.contradictions,
        "open_questions": profile.open_questions,
        "approved_conversation_ids": profile.approved_conversation_ids,
        "generation_mode": profile.generation_mode,
        "created_at": profile.created_at,
    }


@exports_router.get("")
async def list_exports(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    res = await db.execute(select(ExportRecord).order_by(desc(ExportRecord.created_at)))
    return [
        {
            "id": str(e.id),
            "case_id": str(e.case_id),
            "format": e.format,
            "filename": e.filename,
            "sha256_hash": e.sha256_hash,
            "row_or_page_count": e.row_or_page_count,
            "requested_by": str(e.requested_by),
            "created_at": e.created_at,
        }
        for e in res.scalars().all()
    ]


@exports_router.post("/{case_id}")
async def export_case(
    case_id: UUID,
    fmt: str = Query(default="pdf", pattern="^(pdf|csv|xlsx)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.ADMIN, UserRole.INVESTIGATOR, UserRole.ANALYST, UserRole.AUDITOR)
    ),
) -> Response:
    try:
        content, filename, mime, record = await create_hashed_export(
            db,
            case_id=case_id,
            fmt=fmt,
            requested_by=current_user.id,
            actor_role=current_user.role,
        )
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return Response(
        content=content,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Export-SHA256": record.sha256_hash,
            "X-Export-Timestamp": record.created_at.isoformat(),
        },
    )
